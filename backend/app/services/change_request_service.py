from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.ai_governance import ChangeRequest
from app.models.intelligence import Approval
from app.models.mixins import utcnow
from app.models.project import Project
from app.models.user import User
from app.schemas.governance import (
    ApprovalDecisionRequest,
    ApprovalResponse,
    ChangeRequestCreate,
    ChangeRequestDecisionRequest,
    ChangeRequestResponse,
    ChangeRequestUpdate,
)
from app.services.ai_provider_service import AIProviderClient
from app.services.audit_service import AuditService
from app.services.automation_service import AutomationService
from app.services.notification_service import NotificationService


class ChangeRequestService:
    """Manages formal change requests, AI impact recommendations, and human approval routing."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.ai_client = AIProviderClient(self.settings)
        self.audit = AuditService(db)
        self.automation = AutomationService(db, self.settings)
        self.notifications = NotificationService(db, self.settings)

    def _create_approval_for_cr(self, cr: ChangeRequest, actor_id: UUID) -> Approval:
        existing = self.db.scalar(
            select(Approval).where(
                Approval.change_request_id == cr.id,
                Approval.status == "PENDING",
            )
        )
        if existing is not None:
            return existing
        approval = Approval(
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            change_request_id=cr.id,
            approval_type="CHANGE_REQUEST",
            title=f"Change Request: {cr.title}",
            source_metadata={"source_type": cr.source_type},
            requested_by=actor_id,
            status="PENDING",
        )
        self.db.add(approval)
        self.db.flush()
        self.automation.emit_event(
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            event_type="APPROVAL_REQUIRED",
            entity_type="approval",
            entity_id=approval.id,
            safe_payload={
                "approval_type": "CHANGE_REQUEST",
                "title": approval.title,
                "change_request_id": str(cr.id),
            },
        )
        self.notifications.notify_organization_members(
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            event_type="APPROVAL_REQUIRED",
            title="Approval Requested: Change Request",
            message=f"Change request '{cr.title}' has been submitted for approval.",
            severity="WARNING",
            entity_type="change_request",
            entity_id=cr.id,
            dedup_key=f"cr-approval:{cr.id}",
            roles={"OWNER", "ADMIN", "PROJECT_MANAGER"},
        )
        return approval

    def create_change_request(
        self, project: Project, actor: User, payload: ChangeRequestCreate
    ) -> ChangeRequestResponse:
        initial_status = "SUBMITTED" if payload.submit_immediately else "DRAFT"
        cr = ChangeRequest(
            organization_id=project.organization_id,
            project_id=project.id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            requester_user_id=actor.id,
            requester_name=actor.full_name,
            source_type=payload.source_type.upper(),
            affected_requirement_ids=payload.affected_requirement_ids,
            scope_impact=payload.scope_impact,
            schedule_impact=payload.schedule_impact,
            cost_impact=payload.cost_impact,
            supporting_evidence=payload.supporting_evidence,
            status=initial_status,
        )
        self.db.add(cr)
        self.db.flush()

        self.audit.record_event(
            action="change_request.created",
            entity_type="change_request",
            entity_id=cr.id,
            organization_id=project.organization_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=actor.id,
            metadata={"title": cr.title, "status": cr.status},
        )

        if payload.submit_immediately:
            self._create_approval_for_cr(cr, actor.id)
            self.automation.emit_event(
                organization_id=project.organization_id,
                project_id=project.id,
                event_type="CHANGE_REQUEST_SUBMITTED",
                entity_type="change_request",
                entity_id=cr.id,
                safe_payload={"title": cr.title, "requester": actor.full_name},
            )

        self.db.commit()
        self.db.refresh(cr)
        return ChangeRequestResponse.model_validate(cr)

    def list_change_requests(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[ChangeRequestResponse]:
        stmt = select(ChangeRequest).where(ChangeRequest.organization_id == organization_id)
        if project_id is not None:
            stmt = stmt.where(ChangeRequest.project_id == project_id)
        rows = list(self.db.scalars(stmt.order_by(desc(ChangeRequest.updated_at))).all())
        return [ChangeRequestResponse.model_validate(r) for r in rows]

    def update_change_request(
        self,
        organization_id: UUID,
        cr_id: UUID,
        actor: User,
        payload: ChangeRequestUpdate,
    ) -> ChangeRequestResponse:
        cr = self.db.scalar(
            select(ChangeRequest).where(
                ChangeRequest.id == cr_id,
                ChangeRequest.organization_id == organization_id,
            )
        )
        if cr is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found."
            )
        if cr.status in {"APPROVED", "REJECTED"} and payload.status not in {
            None,
            "IMPLEMENTED",
            "CANCELLED",
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot edit a decided change request except marking IMPLEMENTED or CANCELLED.",
            )
        data = payload.model_dump(exclude_unset=True)
        prev_status = cr.status
        for k, v in data.items():
            setattr(cr, k, v.strip() if isinstance(v, str) else v)

        if cr.status in {"SUBMITTED", "UNDER_REVIEW"} and prev_status == "DRAFT":
            self._create_approval_for_cr(cr, actor.id)
            self.automation.emit_event(
                organization_id=cr.organization_id,
                project_id=cr.project_id,
                event_type="CHANGE_REQUEST_SUBMITTED",
                entity_type="change_request",
                entity_id=cr.id,
                safe_payload={"title": cr.title},
            )

        self.audit.record_event(
            action="change_request.updated",
            entity_type="change_request",
            entity_id=cr.id,
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            actor_type="USER",
            actor_id=actor.id,
            metadata={"status": cr.status},
        )
        self.db.commit()
        self.db.refresh(cr)
        return ChangeRequestResponse.model_validate(cr)

    def run_ai_impact_analysis(
        self, organization_id: UUID, cr_id: UUID, actor: User
    ) -> ChangeRequestResponse:
        cr = self.db.scalar(
            select(ChangeRequest).where(
                ChangeRequest.id == cr_id,
                ChangeRequest.organization_id == organization_id,
            )
        )
        if cr is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found."
            )

        def _fallback() -> dict[str, Any]:
            req_count = len(cr.affected_requirement_ids or [])
            return {
                "recommended_scope_impact": cr.scope_impact
                or f"Affects {req_count or 'unspecified'} requirement(s); review acceptance criteria before implementation.",
                "recommended_schedule_impact": cr.schedule_impact
                or ("Estimated +3 to +5 engineering days" if req_count <= 2 else "Estimated +1 to +2 sprints"),
                "risk_level": "HIGH" if req_count >= 3 else "MEDIUM",
                "human_approval_required": True,
                "notes": "AI impact analysis is advisory only; human approval is required.",
            }

        ai_resp = self.ai_client.generate_structured_json(
            system_prompt=(
                "Assess software change request impact. Return JSON: "
                "{\"recommended_scope_impact\": str, \"recommended_schedule_impact\": str, "
                "\"risk_level\": \"LOW\"|\"MEDIUM\"|\"HIGH\", \"human_approval_required\": true, \"notes\": str}"
            ),
            user_prompt=f"Title: {cr.title}\nDescription: {cr.description or ''}\nScope: {cr.scope_impact or ''}\nSchedule: {cr.schedule_impact or ''}",
            fallback_fn=_fallback,
        )
        cr.ai_impact_analysis = {
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            **ai_resp.data,
        }
        self.db.commit()
        self.db.refresh(cr)
        return ChangeRequestResponse.model_validate(cr)

    def decide_change_request(
        self,
        organization_id: UUID,
        cr_id: UUID,
        actor: User,
        payload: ChangeRequestDecisionRequest,
    ) -> ChangeRequestResponse:
        cr = self.db.scalar(
            select(ChangeRequest).where(
                ChangeRequest.id == cr_id,
                ChangeRequest.organization_id == organization_id,
            )
        )
        if cr is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found."
            )
        now = utcnow()
        cr.status = payload.decision
        cr.decided_by = actor.id
        cr.decision_notes = payload.decision_notes
        cr.decided_at = now

        # Resolve any pending Approval records for this change request
        approvals = list(
            self.db.scalars(
                select(Approval).where(
                    Approval.change_request_id == cr.id,
                    Approval.status == "PENDING",
                )
            ).all()
        )
        for app_row in approvals:
            app_row.status = payload.decision
            app_row.approver_id = actor.id
            app_row.decision_notes = payload.decision_notes
            app_row.decided_at = now

        self.audit.record_event(
            action=f"change_request.{payload.decision.lower()}",
            entity_type="change_request",
            entity_id=cr.id,
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            actor_type="USER",
            actor_id=actor.id,
            metadata={"decision": payload.decision, "notes": payload.decision_notes},
        )
        self.automation.emit_event(
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            event_type="APPROVAL_COMPLETED",
            entity_type="change_request",
            entity_id=cr.id,
            safe_payload={
                "title": cr.title,
                "decision": payload.decision,
                "decided_by": actor.full_name,
            },
        )
        self.notifications.notify_organization_members(
            organization_id=cr.organization_id,
            project_id=cr.project_id,
            event_type="APPROVAL_COMPLETED",
            title=f"Change Request {payload.decision}: {cr.title}",
            message=f"{actor.full_name} marked change request '{cr.title}' as {payload.decision}.",
            severity="INFO",
            entity_type="change_request",
            entity_id=cr.id,
            dedup_key=f"cr-decided:{cr.id}:{payload.decision}",
        )
        self.db.commit()
        self.db.refresh(cr)
        return ChangeRequestResponse.model_validate(cr)

    def list_approvals(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[ApprovalResponse]:
        stmt = select(Approval).where(Approval.organization_id == organization_id)
        if project_id is not None:
            stmt = stmt.where(Approval.project_id == project_id)
        rows = list(self.db.scalars(stmt.order_by(desc(Approval.created_at))).all())
        return [ApprovalResponse.model_validate(a) for a in rows]

    def decide_approval(
        self,
        organization_id: UUID,
        approval_id: UUID,
        actor: User,
        payload: ApprovalDecisionRequest,
    ) -> ApprovalResponse:
        app_row = self.db.scalar(
            select(Approval).where(
                Approval.id == approval_id,
                Approval.organization_id == organization_id,
            )
        )
        if app_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Approval record not found."
            )
        if app_row.change_request_id:
            self.decide_change_request(
                organization_id,
                app_row.change_request_id,
                actor,
                ChangeRequestDecisionRequest(
                    decision=payload.decision, decision_notes=payload.decision_notes
                ),
            )
            self.db.refresh(app_row)
            return ApprovalResponse.model_validate(app_row)

        now = utcnow()
        app_row.status = payload.decision
        app_row.approver_id = actor.id
        app_row.decision_notes = payload.decision_notes
        app_row.decided_at = now
        self.audit.record_event(
            action=f"approval.{payload.decision.lower()}",
            entity_type="approval",
            entity_id=app_row.id,
            organization_id=app_row.organization_id,
            project_id=app_row.project_id,
            actor_type="USER",
            actor_id=actor.id,
            metadata={"decision": payload.decision},
        )
        self.automation.emit_event(
            organization_id=app_row.organization_id,
            project_id=app_row.project_id,
            event_type="APPROVAL_COMPLETED",
            entity_type="approval",
            entity_id=app_row.id,
            safe_payload={"decision": payload.decision, "title": app_row.title},
        )
        self.db.commit()
        self.db.refresh(app_row)
        return ApprovalResponse.model_validate(app_row)
