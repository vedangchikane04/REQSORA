import hashlib
import io
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.sanitization import (
    is_safe_storage_path,
    redact_sensitive_data,
    sanitize_error_message,
)
from app.models.ai_governance import (
    ChangeRequest,
    GeneratedReport,
    RequirementAISuggestion,
    RiskHistory,
)
from app.models.automation import (
    ApprovalActivity,
    AutomationErrorLog,
    AutomationEvent,
    AutomationRetryAttempt,
    Notification,
    NotificationDelivery,
    NotificationPreference,
    ProjectAutomationSettings,
    RiskEscalation,
)
from app.models.documents import (
    Document,
    DocumentChunk,
    DocumentExtractionRecord,
    DocumentProcessingJob,
    DocumentVersion,
)
from app.models.github import GitHubRepository, ProjectRepositoryMapping
from app.models.integrations_common import IntegrationSyncLog
from app.models.intelligence import (
    Approval,
    CorrectiveAction,
    DevelopmentEvent,
    ProjectTask,
    PullRequest,
    RequirementEvidence,
    RiskDetection,
    ScopeChange,
)
from app.models.jira import JiraConnection, JiraIssue, JiraProjectMapping
from app.models.mixins import ensure_utc, utcnow
from app.models.organization import Organization, OrganizationMember
from app.models.project import Project
from app.models.requirement import ProjectRequirement
from app.models.user import User
from app.schemas.n8n_integration import (
    ApprovalActivityCreateRequest,
    ApprovalActivityResponse,
    AuthorizedRecipient,
    AutomationErrorLogResponse,
    AutomationErrorReportRequest,
    DeadlineProjectItem,
    DeadlineTaskItem,
    DocumentExtractionResultRequest,
    DocumentExtractionResultResponse,
    EventCompleteRequest,
    EventFailRequest,
    EventReserveRequest,
    EventReserveResponse,
    ExcludedRecipient,
    GitHubActivityIngestRequest,
    GitHubActivityIngestResponse,
    JiraSyncIngestRequest,
    JiraSyncIngestResponse,
    NotificationDeliveryCompleteRequest,
    NotificationDeliveryReserveRequest,
    NotificationDeliveryReserveResponse,
    NotificationDeliveryResponse,
    OutboxClaimRequest,
    OutboxEventItem,
    PendingApprovalItem,
    ProjectAutomationSettingsResponse,
    ProjectAutomationSettingsUpdate,
    ProjectReportingDataResponse,
    ProjectStakeholderItem,
    RecipientAuthorizeRequest,
    RecipientAuthorizeResponse,
    ReportNotifyRecipientResult,
    ReportNotifyRequest,
    ReportNotifyResponse,
    RetryAttemptResponse,
    RetryDispatchRequest,
    RetryDispatchResponse,
    RetryQueueClaimItem,
    RetryQueueClaimRequest,
    RetryResultRequest,
    RetryResultResponse,
    RiskAssessmentSubmitRequest,
    RiskAssessmentSubmitResponse,
    RiskEscalationCreateRequest,
    RiskEscalationResponse,
    ScopeChangeReviewSubmitRequest,
    ScopeChangeReviewSubmitResponse,
    ServiceApprovalCreateRequest,
    ServiceDocumentMetadataResponse,
    ServiceEvidenceSummaryItem,
    ServiceGitHubMappingItem,
    ServiceJiraMappingItem,
    ServiceNotificationCreateRequest,
    ServiceNotificationCreateResponse,
    ServiceNotificationPreferenceResponse,
    ServiceOrganizationItem,
    ServicePendingDocumentItem,
    ServiceProjectItem,
    ServiceProjectRequirementsResponse,
    ServiceReportStoreRequest,
    ServiceReportStoreResponse,
    ServiceRequirementSummaryItem,
)
from app.services.audit_service import AuditService
from app.services.automation_service import calculate_backoff_seconds
from app.services.document_pipeline_service import STORAGE_ROOT

_SEVERITY_RANK = {"INFO": 0, "WARNING": 1, "HIGH": 2, "CRITICAL": 3}
_DEFAULT_REPORT_DIR = Path(__file__).resolve().parents[2] / "storage" / "reports"


def _map_jira_status_to_task_status(status_cat: str | None, status_name: str) -> str:
    cat = (status_cat or "").lower()
    if cat == "done" or status_name.lower() in {"done", "closed", "resolved"}:
        return "DONE"
    if cat == "indeterminate" or "progress" in status_name.lower():
        return "IN_PROGRESS"
    return "OPEN"


def _default_project_settings_response(
    organization_id: UUID, project_id: UUID
) -> ProjectAutomationSettingsResponse:
    return ProjectAutomationSettingsResponse(
        organization_id=organization_id,
        project_id=project_id,
        automations_enabled=True,
        deadline_monitoring_enabled=True,
        deadline_warning_days=7,
        risk_escalation_enabled=True,
        risk_escalation_threshold=70.0,
        scope_change_review_enabled=True,
        approval_reminders_enabled=True,
        approval_reminder_hours=24,
        document_extraction_enabled=True,
        github_sync_enabled=True,
        jira_sync_enabled=True,
        reporting_enabled=True,
        report_cadence="WEEKLY",
        default_channels=["IN_APP", "EMAIL"],
        max_retry_attempts=3,
        custom_settings={},
        updated_by=None,
        updated_at=None,
    )


class N8nIntegrationService:
    """Backend capabilities for REQSORA's 12 main and 4 supporting n8n workflows."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.audit = AuditService(db)

    # ------------------------------------------------------------------
    # Tenant & Project Scoping Helpers
    # ------------------------------------------------------------------
    def _ensure_org_exists(self, organization_id: UUID) -> Organization:
        org = self.db.get(Organization, organization_id)
        if org is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found."
            )
        return org

    def _require_project_in_org(self, project_id: UUID, organization_id: UUID) -> Project:
        project = self.db.get(Project, project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Project not found."
            )
        if project.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Project does not belong to the specified organization.",
            )
        return project

    def _get_project_settings_row(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectAutomationSettings | None:
        return self.db.scalar(
            select(ProjectAutomationSettings).where(
                ProjectAutomationSettings.project_id == project_id,
                ProjectAutomationSettings.organization_id == organization_id,
            )
        )

    def _require_automation_event_in_org(
        self, event_id: UUID, organization_id: UUID
    ) -> AutomationEvent:
        ev = self.db.get(AutomationEvent, event_id)
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced automation event not found.",
            )
        if ev.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Referenced automation event does not belong to the specified organization.",
            )
        return ev

    def _report_storage_dir(self) -> Path:
        if self.settings.REPORT_STORAGE_DIR and self.settings.REPORT_STORAGE_DIR.strip():
            return Path(self.settings.REPORT_STORAGE_DIR.strip())
        return _DEFAULT_REPORT_DIR

    def _calculate_backoff_seconds(self, attempt_number: int) -> int:
        return calculate_backoff_seconds(attempt_number, self.settings)

    # ------------------------------------------------------------------
    # 1. Atomic Automation Event Reservation & Outbox
    # ------------------------------------------------------------------
    def reserve_event(
        self, payload: EventReserveRequest, *, worker_id: str
    ) -> EventReserveResponse:
        self._ensure_org_exists(payload.organization_id)
        if payload.project_id is not None:
            self._require_project_in_org(payload.project_id, payload.organization_id)

        now = utcnow()
        lease_until = now + timedelta(seconds=payload.lease_seconds)
        safe_payload = redact_sensitive_data(payload.payload or {})
        idem_key = payload.idempotency_key.strip()
        event_type = payload.event_type.strip().upper()
        locked_by = (worker_id or "n8n-worker")[:160]

        ev = AutomationEvent(
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            event_type=event_type,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            idempotency_key=idem_key,
            source_workflow=payload.source_workflow,
            correlation_id=payload.correlation_id,
            payload={
                "event_type": event_type,
                "organization_id": str(payload.organization_id),
                "project_id": str(payload.project_id) if payload.project_id else None,
                "idempotency_key": idem_key,
                "timestamp": now.isoformat(),
                **safe_payload,
            },
            status="RESERVED",
            retry_count=0,
            max_attempts=payload.max_attempts,
            locked_by=locked_by,
            locked_at=now,
            lease_expires_at=lease_until,
        )

        try:
            with self.db.begin_nested():
                self.db.add(ev)
                self.db.flush()
            self.db.commit()
            return EventReserveResponse(
                reserved=True,
                duplicate=False,
                reason="reserved_new",
                event_id=ev.id,
                organization_id=ev.organization_id,
                project_id=ev.project_id,
                event_type=ev.event_type,
                idempotency_key=idem_key,
                status=ev.status,
                retry_count=ev.retry_count,
                max_attempts=ev.max_attempts,
                locked_by=ev.locked_by,
                lease_expires_at=ev.lease_expires_at,
            )
        except IntegrityError:
            # Atomic conditional UPDATE ensures only one concurrent caller can reclaim an expired/retryable lease.
            existing = self.db.scalar(
                select(AutomationEvent).where(
                    AutomationEvent.organization_id == payload.organization_id,
                    AutomationEvent.idempotency_key == idem_key,
                )
            )
            if existing is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Duplicate event reservation conflict.",
                )

            reclaim_stmt = (
                update(AutomationEvent)
                .where(
                    AutomationEvent.id == existing.id,
                    AutomationEvent.organization_id == payload.organization_id,
                    or_(
                        AutomationEvent.status.in_(["PENDING", "RETRYING"]),
                        and_(
                            AutomationEvent.status == "RESERVED",
                            AutomationEvent.lease_expires_at.is_not(None),
                            AutomationEvent.lease_expires_at < now,
                        ),
                    ),
                    AutomationEvent.retry_count < AutomationEvent.max_attempts,
                )
                .values(
                    status="RESERVED",
                    locked_by=locked_by,
                    locked_at=now,
                    lease_expires_at=lease_until,
                    updated_at=now,
                )
            )
            res = self.db.execute(
                reclaim_stmt, execution_options={"synchronize_session": False}
            )
            self.db.commit()
            self.db.refresh(existing)

            if res.rowcount == 1:
                return EventReserveResponse(
                    reserved=True,
                    duplicate=True,
                    reason="reclaimed_lease",
                    event_id=existing.id,
                    organization_id=existing.organization_id,
                    project_id=existing.project_id,
                    event_type=existing.event_type,
                    idempotency_key=idem_key,
                    status=existing.status,
                    retry_count=existing.retry_count,
                    max_attempts=existing.max_attempts,
                    locked_by=existing.locked_by,
                    lease_expires_at=existing.lease_expires_at,
                )

            return EventReserveResponse(
                reserved=False,
                duplicate=True,
                reason=f"already_{existing.status.lower()}",
                event_id=existing.id,
                organization_id=existing.organization_id,
                project_id=existing.project_id,
                event_type=existing.event_type,
                idempotency_key=idem_key,
                status=existing.status,
                retry_count=existing.retry_count,
                max_attempts=existing.max_attempts,
                locked_by=existing.locked_by,
                lease_expires_at=existing.lease_expires_at,
            )

    def complete_event(
        self, event_id: UUID, payload: EventCompleteRequest
    ) -> OutboxEventItem:
        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == payload.organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        # Idempotent terminal guard: never create duplicate SUCCEEDED attempt rows
        if ev.status in {"DELIVERED", "SKIPPED", "DEAD_LETTER"}:
            return OutboxEventItem.model_validate(ev)

        now = utcnow()
        ev.status = "DELIVERED" if payload.status in {"DELIVERED", "COMPLETED"} else payload.status
        ev.completed_at = now
        ev.locked_by = None
        ev.lease_expires_at = None
        ev.last_error = None
        ev.last_error_code = None
        max_attempt = int(
            self.db.scalar(
                select(func.max(AutomationRetryAttempt.attempt_number)).where(
                    AutomationRetryAttempt.automation_event_id == ev.id
                )
            )
            or 0
        )
        self.db.add(
            AutomationRetryAttempt(
                organization_id=ev.organization_id,
                automation_event_id=ev.id,
                attempt_number=max(max_attempt + 1, ev.retry_count + 1),
                status="SUCCEEDED",
                workflow_name=payload.workflow_name or ev.source_workflow,
                execution_id=payload.execution_id,
                started_at=ensure_utc(ev.locked_at) or now,
                completed_at=now,
            )
        )
        self.db.commit()
        self.db.refresh(ev)
        return OutboxEventItem.model_validate(ev)

    def fail_event(self, event_id: UUID, payload: EventFailRequest) -> RetryResultResponse:
        return self.record_retry_result(
            event_id,
            RetryResultRequest(
                organization_id=payload.organization_id,
                succeeded=False,
                error_code=payload.error_code if payload.retryable else "NON_RETRYABLE",
                error_message=payload.error_message,
                workflow_name=payload.workflow_name,
                execution_id=payload.execution_id,
            ),
            force_dead_letter=not payload.retryable,
        )

    def claim_outbox_events(
        self, payload: OutboxClaimRequest, *, worker_id: str
    ) -> list[OutboxEventItem]:
        now = utcnow()
        lease_until = now + timedelta(seconds=payload.lease_seconds)
        stmt = select(AutomationEvent).where(
            or_(
                AutomationEvent.status == "PENDING",
                and_(
                    AutomationEvent.status == "RETRYING",
                    or_(
                        AutomationEvent.next_retry_at.is_(None),
                        AutomationEvent.next_retry_at <= now,
                    ),
                ),
                and_(
                    AutomationEvent.status == "RESERVED",
                    AutomationEvent.lease_expires_at.is_not(None),
                    AutomationEvent.lease_expires_at < now,
                ),
            ),
            AutomationEvent.retry_count < AutomationEvent.max_attempts,
        )
        if payload.organization_id is not None:
            stmt = stmt.where(AutomationEvent.organization_id == payload.organization_id)
        if payload.event_types:
            norm = [et.strip().upper() for et in payload.event_types if et.strip()]
            if norm:
                stmt = stmt.where(AutomationEvent.event_type.in_(norm))

        candidates = list(
            self.db.scalars(
                stmt.order_by(AutomationEvent.created_at.asc()).limit(payload.limit)
            ).all()
        )
        claimed: list[OutboxEventItem] = []
        locked_by = (worker_id or "n8n-dispatcher")[:160]
        for ev in candidates:
            res = self.db.execute(
                update(AutomationEvent)
                .where(
                    AutomationEvent.id == ev.id,
                    AutomationEvent.organization_id == ev.organization_id,
                    or_(
                        AutomationEvent.status.in_(["PENDING", "RETRYING"]),
                        and_(
                            AutomationEvent.status == "RESERVED",
                            AutomationEvent.lease_expires_at.is_not(None),
                            AutomationEvent.lease_expires_at < now,
                        ),
                    ),
                )
                .values(
                    status="RESERVED",
                    locked_by=locked_by,
                    locked_at=now,
                    lease_expires_at=lease_until,
                    updated_at=now,
                ),
                execution_options={"synchronize_session": False},
            )
            if res.rowcount == 1:
                self.db.refresh(ev)
                claimed.append(OutboxEventItem.model_validate(ev))
        self.db.commit()
        return claimed

    # ------------------------------------------------------------------
    # 2. Project Automation Settings
    # ------------------------------------------------------------------
    def get_project_settings(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectAutomationSettingsResponse:
        self._require_project_in_org(project_id, organization_id)
        row = self.db.scalar(
            select(ProjectAutomationSettings).where(
                ProjectAutomationSettings.project_id == project_id,
                ProjectAutomationSettings.organization_id == organization_id,
            )
        )
        if row is None:
            return _default_project_settings_response(organization_id, project_id)
        return ProjectAutomationSettingsResponse.model_validate(row)

    def update_project_settings(
        self,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        payload: ProjectAutomationSettingsUpdate,
    ) -> ProjectAutomationSettingsResponse:
        self._require_project_in_org(project_id, organization_id)
        row = self.db.scalar(
            select(ProjectAutomationSettings).where(
                ProjectAutomationSettings.project_id == project_id,
                ProjectAutomationSettings.organization_id == organization_id,
            )
        )
        if row is None:
            row = ProjectAutomationSettings(
                organization_id=organization_id,
                project_id=project_id,
                default_channels=["IN_APP", "EMAIL"],
                custom_settings={},
                updated_by=user_id,
            )
            self.db.add(row)
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            if key == "custom_settings" and value is not None:
                value = redact_sensitive_data(value)
            setattr(row, key, value)
        row.updated_by = user_id
        self.audit.record_event(
            action="automation.project_settings_updated",
            entity_type="project_automation_settings",
            entity_id=project_id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"updated_fields": sorted(data.keys())},
        )
        self.db.commit()
        self.db.refresh(row)
        return ProjectAutomationSettingsResponse.model_validate(row)

    # ------------------------------------------------------------------
    # 3. Notifications: Authorization, Atomic Delivery Reservation & In-App
    # ------------------------------------------------------------------
    def _is_channel_allowed(
        self,
        pref: NotificationPreference | None,
        *,
        channel: str,
        event_type: str,
        severity: str,
    ) -> tuple[bool, str | None]:
        if pref is None:
            return True, None
        muted = {e.upper() for e in (pref.muted_event_types or [])}
        if event_type.upper() in muted or "*" in muted:
            return False, "event_muted"
        min_rank = _SEVERITY_RANK.get((pref.min_severity or "INFO").upper(), 0)
        cur_rank = _SEVERITY_RANK.get(severity.upper(), 0)
        if cur_rank < min_rank:
            return False, "below_min_severity"
        ch = channel.upper()
        if ch == "IN_APP" and not pref.in_app_enabled:
            return False, "in_app_disabled"
        if ch == "EMAIL" and not pref.email_enabled:
            return False, "email_disabled"
        if ch == "SLACK" and not pref.slack_enabled:
            return False, "slack_disabled"
        return True, None

    def authorize_recipients(
        self, payload: RecipientAuthorizeRequest
    ) -> RecipientAuthorizeResponse:
        self._ensure_org_exists(payload.organization_id)
        if payload.project_id is not None:
            self._require_project_in_org(payload.project_id, payload.organization_id)

        stmt = (
            select(OrganizationMember, User)
            .join(User, User.id == OrganizationMember.user_id)
            .where(OrganizationMember.organization_id == payload.organization_id)
        )
        if payload.roles:
            allowed_roles = [r.strip().upper() for r in payload.roles if r.strip()]
            if allowed_roles:
                stmt = stmt.where(OrganizationMember.role.in_(allowed_roles))
        rows = self.db.execute(stmt).all()
        member_map = {user.id: (member, user) for member, user in rows}

        authorized: list[AuthorizedRecipient] = []
        excluded: list[ExcludedRecipient] = []

        target_ids = (
            list(dict.fromkeys(payload.candidate_user_ids))
            if payload.candidate_user_ids is not None
            else list(member_map.keys())
        )
        for uid in target_ids:
            entry = member_map.get(uid)
            if entry is None:
                excluded.append(ExcludedRecipient(user_id=uid, reason="not_authorized_member"))
                continue
            member, user = entry
            pref = self.db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.organization_id == payload.organization_id,
                    NotificationPreference.user_id == uid,
                )
            )
            ok, reason = self._is_channel_allowed(
                pref,
                channel=payload.channel,
                event_type=payload.event_type,
                severity=payload.severity,
            )
            if not ok:
                excluded.append(ExcludedRecipient(user_id=uid, reason=reason or "filtered"))
                continue
            authorized.append(
                AuthorizedRecipient(
                    user_id=user.id,
                    email=user.email,
                    full_name=user.full_name,
                    role=member.role,
                )
            )

        return RecipientAuthorizeResponse(
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            event_type=payload.event_type.upper(),
            channel=payload.channel.upper(),
            severity=payload.severity.upper(),
            authorized=authorized,
            excluded=excluded,
        )

    def reserve_notification_delivery(
        self, payload: NotificationDeliveryReserveRequest
    ) -> NotificationDeliveryReserveResponse:
        self._ensure_org_exists(payload.organization_id)
        if payload.project_id is not None:
            self._require_project_in_org(payload.project_id, payload.organization_id)

        membership = self.db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == payload.organization_id,
                OrganizationMember.user_id == payload.user_id,
            )
        )
        if membership is None:
            return NotificationDeliveryReserveResponse(
                reserved=False,
                duplicate=False,
                authorized=False,
                reason="recipient_not_org_member",
                delivery_id=None,
                idempotency_key=payload.idempotency_key,
                status="SKIPPED",
            )

        pref = self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == payload.organization_id,
                NotificationPreference.user_id == payload.user_id,
            )
        )
        allowed, deny_reason = self._is_channel_allowed(
            pref,
            channel=payload.channel,
            event_type=payload.event_type,
            severity=payload.severity,
        )
        if not allowed:
            return NotificationDeliveryReserveResponse(
                reserved=False,
                duplicate=False,
                authorized=False,
                reason=deny_reason or "preference_disabled",
                delivery_id=None,
                idempotency_key=payload.idempotency_key,
                status="SKIPPED",
            )

        now = utcnow()
        delivery = NotificationDelivery(
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            user_id=payload.user_id,
            channel=payload.channel.upper(),
            event_type=payload.event_type.upper(),
            idempotency_key=payload.idempotency_key.strip(),
            status="RESERVED",
            attempt_count=1,
            source_workflow=payload.source_workflow,
            metadata_json=redact_sensitive_data(payload.metadata or {}),
            reserved_at=now,
        )
        try:
            with self.db.begin_nested():
                self.db.add(delivery)
                self.db.flush()
            self.db.commit()
            return NotificationDeliveryReserveResponse(
                reserved=True,
                duplicate=False,
                authorized=True,
                reason="reserved",
                delivery_id=delivery.id,
                idempotency_key=delivery.idempotency_key,
                status=delivery.status,
            )
        except IntegrityError:
            existing = self.db.scalar(
                select(NotificationDelivery).where(
                    NotificationDelivery.organization_id == payload.organization_id,
                    NotificationDelivery.idempotency_key == payload.idempotency_key.strip(),
                )
            )
            return NotificationDeliveryReserveResponse(
                reserved=False,
                duplicate=True,
                authorized=True,
                reason="duplicate_delivery",
                delivery_id=existing.id if existing else None,
                idempotency_key=payload.idempotency_key.strip(),
                status=existing.status if existing else "DUPLICATE",
            )

    def complete_notification_delivery(
        self, delivery_id: UUID, payload: NotificationDeliveryCompleteRequest
    ) -> NotificationDeliveryResponse:
        row = self.db.scalar(
            select(NotificationDelivery).where(
                NotificationDelivery.id == delivery_id,
                NotificationDelivery.organization_id == payload.organization_id,
            )
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification delivery record not found.",
            )
        now = utcnow()
        row.status = payload.status.upper()
        if payload.provider_message_id:
            row.provider_message_id = payload.provider_message_id[:200]
        if payload.error_message:
            row.error_message = sanitize_error_message(payload.error_message)
        if payload.notification_id is not None:
            notif = self.db.scalar(
                select(Notification).where(
                    Notification.id == payload.notification_id,
                    Notification.organization_id == payload.organization_id,
                )
            )
            if notif is not None:
                row.notification_id = notif.id
        if payload.metadata:
            row.metadata_json = {
                **(row.metadata_json or {}),
                **redact_sensitive_data(payload.metadata),
            }
        if row.status == "SENT":
            row.sent_at = now
            row.error_message = None
        self.db.commit()
        self.db.refresh(row)
        return NotificationDeliveryResponse.model_validate(row)

    def create_in_app_notification(
        self, payload: ServiceNotificationCreateRequest
    ) -> ServiceNotificationCreateResponse:
        self._ensure_org_exists(payload.organization_id)
        if payload.project_id is not None:
            self._require_project_in_org(payload.project_id, payload.organization_id)

        membership = self.db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == payload.organization_id,
                OrganizationMember.user_id == payload.user_id,
            )
        )
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Target user is not a member of the organization.",
            )

        pref = self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == payload.organization_id,
                NotificationPreference.user_id == payload.user_id,
            )
        )
        allowed, reason = self._is_channel_allowed(
            pref,
            channel="IN_APP",
            event_type=payload.event_type,
            severity=payload.severity,
        )
        if not allowed:
            return ServiceNotificationCreateResponse(
                created=False,
                duplicate=False,
                skipped_reason=reason,
                notification_id=None,
                user_id=payload.user_id,
                dedup_key=payload.dedup_key,
            )

        notif = Notification(
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            user_id=payload.user_id,
            event_type=payload.event_type.upper(),
            title=sanitize_error_message(payload.title, max_length=255) or "Notification",
            message=sanitize_error_message(payload.message, max_length=4000) or "",
            severity=payload.severity.upper(),
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            dedup_key=payload.dedup_key.strip(),
            is_read=False,
            email_status="SKIPPED",
        )
        try:
            with self.db.begin_nested():
                self.db.add(notif)
                self.db.flush()
            self.db.commit()
            return ServiceNotificationCreateResponse(
                created=True,
                duplicate=False,
                notification_id=notif.id,
                user_id=notif.user_id,
                dedup_key=payload.dedup_key.strip(),
            )
        except IntegrityError:
            existing = self.db.scalar(
                select(Notification).where(
                    Notification.organization_id == payload.organization_id,
                    Notification.user_id == payload.user_id,
                    Notification.dedup_key == payload.dedup_key.strip(),
                )
            )
            return ServiceNotificationCreateResponse(
                created=False,
                duplicate=True,
                notification_id=existing.id if existing else None,
                user_id=payload.user_id,
                dedup_key=payload.dedup_key.strip(),
            )

    def list_notification_deliveries(
        self, organization_id: UUID, *, user_id: UUID | None = None, limit: int = 50
    ) -> list[NotificationDeliveryResponse]:
        stmt = select(NotificationDelivery).where(
            NotificationDelivery.organization_id == organization_id
        )
        if user_id is not None:
            stmt = stmt.where(NotificationDelivery.user_id == user_id)
        rows = list(
            self.db.scalars(
                stmt.order_by(desc(NotificationDelivery.created_at)).limit(limit)
            ).all()
        )
        return [NotificationDeliveryResponse.model_validate(r) for r in rows]

    # ------------------------------------------------------------------
    # 4. Approvals & Approval Activity
    # ------------------------------------------------------------------
    def list_pending_approvals(
        self,
        organization_id: UUID,
        *,
        project_id: UUID | None = None,
        min_age_hours: float = 0.0,
    ) -> list[PendingApprovalItem]:
        stmt = select(Approval).where(
            Approval.organization_id == organization_id,
            Approval.status == "PENDING",
        )
        if project_id is not None:
            self._require_project_in_org(project_id, organization_id)
            stmt = stmt.where(Approval.project_id == project_id)
        rows = list(self.db.scalars(stmt.order_by(Approval.created_at.asc())).all())
        now = utcnow()
        out: list[PendingApprovalItem] = []
        for a in rows:
            created = ensure_utc(a.created_at) or now
            age_hours = max(0.0, round((now - created).total_seconds() / 3600.0, 2))
            if age_hours < min_age_hours:
                continue
            out.append(
                PendingApprovalItem(
                    id=a.id,
                    organization_id=a.organization_id,
                    project_id=a.project_id,
                    approval_type=a.approval_type,
                    title=a.title,
                    status=a.status,
                    change_request_id=a.change_request_id,
                    corrective_action_id=a.corrective_action_id,
                    requirement_id=a.requirement_id,
                    age_hours=age_hours,
                    created_at=a.created_at,
                )
            )
        return out

    def create_approval_request(
        self, project_id: UUID, payload: ServiceApprovalCreateRequest
    ) -> tuple[Approval, bool]:
        self._require_project_in_org(project_id, payload.organization_id)

        # P0: Validate linked entity ownership inside (organization_id, project_id)
        if payload.change_request_id is not None:
            cr = self.db.get(ChangeRequest, payload.change_request_id)
            if cr is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced change request not found.",
                )
            if cr.organization_id != payload.organization_id or cr.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Referenced change request does not belong to this project/organization.",
                )
        if payload.corrective_action_id is not None:
            ca = self.db.get(CorrectiveAction, payload.corrective_action_id)
            if ca is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced corrective action not found.",
                )
            if ca.organization_id != payload.organization_id or ca.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Referenced corrective action does not belong to this project/organization.",
                )
        if payload.requirement_id is not None:
            req = self.db.get(ProjectRequirement, payload.requirement_id)
            if req is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced requirement not found.",
                )
            if req.organization_id != payload.organization_id or req.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Referenced requirement does not belong to this project/organization.",
                )

        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None
        if idem_key:
            existing_act = self.db.scalar(
                select(ApprovalActivity).where(
                    ApprovalActivity.organization_id == payload.organization_id,
                    ApprovalActivity.idempotency_key == idem_key,
                )
            )
            if existing_act is not None:
                if existing_act.project_id != project_id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="idempotency_key already used for a different project.",
                    )
                existing_app = self.db.get(Approval, existing_act.approval_id)
                if existing_app is not None:
                    return existing_app, True

        meta = redact_sensitive_data(payload.source_metadata or {})
        if idem_key:
            meta["idempotency_key"] = idem_key
        approval = Approval(
            organization_id=payload.organization_id,
            project_id=project_id,
            approval_type=payload.approval_type,
            title=payload.title[:255],
            change_request_id=payload.change_request_id,
            corrective_action_id=payload.corrective_action_id,
            requirement_id=payload.requirement_id,
            source_metadata=meta,
            status="PENDING",
        )
        act = ApprovalActivity(
            organization_id=payload.organization_id,
            project_id=project_id,
            activity_type="REQUESTED",
            actor_type="AUTOMATION",
            summary=f"Review requested: {approval.title}"[:300],
            details_json=meta,
            idempotency_key=idem_key,
            source_workflow=payload.source_workflow,
        )
        try:
            with self.db.begin_nested():
                self.db.add(approval)
                self.db.flush()
                act.approval_id = approval.id
                self.db.add(act)
                self.db.flush()
        except IntegrityError:
            existing_act = self.db.scalar(
                select(ApprovalActivity).where(
                    ApprovalActivity.organization_id == payload.organization_id,
                    ApprovalActivity.idempotency_key == idem_key,
                )
            )
            if existing_act is not None:
                if existing_act.project_id != project_id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="idempotency_key already used for a different project.",
                    )
                existing_app = self.db.get(Approval, existing_act.approval_id)
                if existing_app is not None:
                    return existing_app, True
            raise

        self.audit.record_event(
            action="approval.requested_by_automation",
            entity_type="approval",
            entity_id=approval.id,
            organization_id=payload.organization_id,
            project_id=project_id,
            actor_type="AUTOMATION",
            metadata={"approval_type": approval.approval_type, "title": approval.title},
        )
        self.db.commit()
        self.db.refresh(approval)
        return approval, False

    def record_approval_activity(
        self, approval_id: UUID, payload: ApprovalActivityCreateRequest
    ) -> tuple[ApprovalActivityResponse, bool]:
        approval = self.db.scalar(
            select(Approval).where(
                Approval.id == approval_id,
                Approval.organization_id == payload.organization_id,
            )
        )
        if approval is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Approval record not found."
            )
        act = ApprovalActivity(
            organization_id=payload.organization_id,
            project_id=approval.project_id,
            approval_id=approval.id,
            activity_type=payload.activity_type,
            actor_type="AUTOMATION",
            summary=sanitize_error_message(payload.summary, max_length=300) or "",
            details_json=redact_sensitive_data(payload.details or {}),
            idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
            source_workflow=payload.source_workflow,
        )
        try:
            with self.db.begin_nested():
                self.db.add(act)
                self.db.flush()
            self.db.commit()
            self.db.refresh(act)
            return ApprovalActivityResponse.model_validate(act), False
        except IntegrityError:
            existing = self.db.scalar(
                select(ApprovalActivity).where(
                    ApprovalActivity.organization_id == payload.organization_id,
                    ApprovalActivity.idempotency_key == payload.idempotency_key.strip(),
                )
            )
            return ApprovalActivityResponse.model_validate(existing), True

    def list_approval_activities(
        self, organization_id: UUID, approval_id: UUID
    ) -> list[ApprovalActivityResponse]:
        approval = self.db.scalar(
            select(Approval).where(
                Approval.id == approval_id,
                Approval.organization_id == organization_id,
            )
        )
        if approval is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Approval record not found."
            )
        rows = list(
            self.db.scalars(
                select(ApprovalActivity)
                .where(
                    ApprovalActivity.approval_id == approval_id,
                    ApprovalActivity.organization_id == organization_id,
                )
                .order_by(desc(ApprovalActivity.created_at))
            ).all()
        )
        return [ApprovalActivityResponse.model_validate(r) for r in rows]

    # ------------------------------------------------------------------
    # 5. Deadline Monitoring Data
    # ------------------------------------------------------------------
    def _build_deadline_item(
        self, project: Project, *, window_days: int | None = None
    ) -> DeadlineProjectItem:
        settings_row = self.db.scalar(
            select(ProjectAutomationSettings).where(
                ProjectAutomationSettings.project_id == project.id,
                ProjectAutomationSettings.organization_id == project.organization_id,
            )
        )
        warn_days = (
            window_days
            if window_days is not None
            else (settings_row.deadline_warning_days if settings_row else 7)
        )
        today = date.today()
        proj_days_remaining = (
            (project.target_date - today).days if project.target_date is not None else None
        )
        proj_overdue = (
            proj_days_remaining is not None
            and proj_days_remaining < 0
            and project.status not in {"COMPLETED", "CANCELLED"}
        )

        tasks = list(
            self.db.scalars(
                select(ProjectTask).where(
                    ProjectTask.organization_id == project.organization_id,
                    ProjectTask.project_id == project.id,
                    ProjectTask.due_date.is_not(None),
                    ProjectTask.status != "DONE",
                )
            ).all()
        )
        upcoming: list[DeadlineTaskItem] = []
        overdue: list[DeadlineTaskItem] = []
        for t in tasks:
            if t.due_date is None:
                continue
            rem = (t.due_date - today).days
            item = DeadlineTaskItem(
                task_id=t.id,
                external_key=t.external_key,
                title=t.title,
                status=t.status,
                due_date=t.due_date,
                days_remaining=rem,
                is_overdue=rem < 0,
                assignee_email=t.assignee_email,
            )
            if rem < 0:
                overdue.append(item)
            elif rem <= warn_days:
                upcoming.append(item)

        pending_approvals_count = int(
            self.db.scalar(
                select(func.count(Approval.id)).where(
                    Approval.organization_id == project.organization_id,
                    Approval.project_id == project.id,
                    Approval.status == "PENDING",
                )
            )
            or 0
        )

        return DeadlineProjectItem(
            project_id=project.id,
            organization_id=project.organization_id,
            project_name=project.name,
            project_status=project.status,
            priority=project.priority,
            target_date=project.target_date,
            days_remaining=proj_days_remaining,
            is_overdue=proj_overdue,
            deadline_warning_days=warn_days,
            upcoming_tasks=upcoming,
            overdue_tasks=overdue,
            pending_approvals_count=pending_approvals_count,
        )

    def get_project_deadlines(
        self, organization_id: UUID, project_id: UUID, *, window_days: int | None = None
    ) -> DeadlineProjectItem:
        project = self._require_project_in_org(project_id, organization_id)
        ps = self._get_project_settings_row(organization_id, project_id)
        if ps is not None and (
            not ps.automations_enabled or not ps.deadline_monitoring_enabled
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Deadline monitoring is disabled for this project.",
            )
        return self._build_deadline_item(project, window_days=window_days)

    def list_org_deadlines(
        self, organization_id: UUID, *, window_days: int | None = None
    ) -> list[DeadlineProjectItem]:
        self._ensure_org_exists(organization_id)
        projects = list(
            self.db.scalars(
                select(Project).where(
                    Project.organization_id == organization_id,
                    Project.status.notin_(["COMPLETED", "CANCELLED"]),
                )
            ).all()
        )
        items: list[DeadlineProjectItem] = []
        for p in projects:
            ps = self.db.scalar(
                select(ProjectAutomationSettings).where(
                    ProjectAutomationSettings.project_id == p.id,
                    ProjectAutomationSettings.organization_id == organization_id,
                )
            )
            if ps is not None and (
                not ps.automations_enabled or not ps.deadline_monitoring_enabled
            ):
                continue
            item = self._build_deadline_item(p, window_days=window_days)
            if (
                item.is_overdue
                or (
                    item.days_remaining is not None
                    and item.days_remaining <= item.deadline_warning_days
                )
                or item.upcoming_tasks
                or item.overdue_tasks
            ):
                items.append(item)
        return items

    # ------------------------------------------------------------------
    # 6. Scope-Change Review Requests
    # ------------------------------------------------------------------
    def list_pending_scope_changes(
        self, organization_id: UUID, project_id: UUID
    ) -> list[ScopeChange]:
        self._require_project_in_org(project_id, organization_id)
        return list(
            self.db.scalars(
                select(ScopeChange)
                .where(
                    ScopeChange.organization_id == organization_id,
                    ScopeChange.project_id == project_id,
                    ScopeChange.review_status == "PENDING_REVIEW",
                )
                .order_by(desc(ScopeChange.detected_at))
            ).all()
        )

    def submit_scope_change_review(
        self, project_id: UUID, payload: ScopeChangeReviewSubmitRequest
    ) -> ScopeChangeReviewSubmitResponse:
        self._require_project_in_org(project_id, payload.organization_id)
        ps = self._get_project_settings_row(payload.organization_id, project_id)
        if ps is not None and (
            not ps.automations_enabled or not ps.scope_change_review_enabled
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated scope-change review is disabled for this project.",
            )

        # P0: Validate affected_requirement_ids belong to (organization_id, project_id)
        validated_req_ids: list[str] = []
        for raw_rid in payload.affected_requirement_ids:
            try:
                rid = UUID(str(raw_rid))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid requirement UUID in affected_requirement_ids: {raw_rid}",
                )
            req = self.db.get(ProjectRequirement, rid)
            if req is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Affected requirement not found: {rid}",
                )
            if req.organization_id != payload.organization_id or req.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Affected requirement does not belong to this project/organization.",
                )
            validated_req_ids.append(str(rid))

        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None
        if idem_key:
            existing_sc = self.db.scalar(
                select(ScopeChange).where(
                    ScopeChange.organization_id == payload.organization_id,
                    ScopeChange.idempotency_key == idem_key,
                )
            )
            if existing_sc is not None:
                existing_act = self.db.scalar(
                    select(ApprovalActivity).where(
                        ApprovalActivity.organization_id == payload.organization_id,
                        ApprovalActivity.idempotency_key == idem_key,
                    )
                )
                return ScopeChangeReviewSubmitResponse(
                    scope_change_id=existing_sc.id,
                    approval_id=existing_act.approval_id if existing_act else None,
                    review_status=existing_sc.review_status,
                    created=False,
                    duplicate=True,
                )
            existing_act = self.db.scalar(
                select(ApprovalActivity).where(
                    ApprovalActivity.organization_id == payload.organization_id,
                    ApprovalActivity.idempotency_key == idem_key,
                )
            )
            if existing_act is not None:
                sc_id_str = (existing_act.details_json or {}).get("scope_change_id")
                sc_obj = self.db.get(ScopeChange, UUID(sc_id_str)) if sc_id_str else None
                return ScopeChangeReviewSubmitResponse(
                    scope_change_id=sc_obj.id if sc_obj else existing_act.approval_id,
                    approval_id=existing_act.approval_id,
                    review_status=sc_obj.review_status if sc_obj else "PENDING_REVIEW",
                    created=False,
                    duplicate=True,
                )

        if payload.scope_change_id is not None:
            sc = self.db.scalar(
                select(ScopeChange).where(
                    ScopeChange.id == payload.scope_change_id,
                    ScopeChange.organization_id == payload.organization_id,
                    ScopeChange.project_id == project_id,
                )
            )
            if sc is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Scope change finding not found.",
                )
            created_sc = False
        else:
            sc = ScopeChange(
                organization_id=payload.organization_id,
                project_id=project_id,
                title=payload.title[:255],
                description=sanitize_error_message(payload.description, max_length=4000),
                change_type=payload.change_type.upper(),
                impact_level=payload.severity.upper(),
                severity=payload.severity.upper(),
                status="DETECTED",
                review_status="PENDING_REVIEW",
                detected_source=payload.detected_source,
                affected_requirement_ids=validated_req_ids,
                evidence_refs=redact_sensitive_data(payload.evidence_refs or []),
                confidence_score=payload.confidence_score,
                recommended_action=sanitize_error_message(
                    payload.recommended_action, max_length=2000
                ),
                idempotency_key=idem_key,
                detected_at=utcnow(),
            )
            try:
                with self.db.begin_nested():
                    self.db.add(sc)
                    self.db.flush()
            except IntegrityError:
                existing_sc = self.db.scalar(
                    select(ScopeChange).where(
                        ScopeChange.organization_id == payload.organization_id,
                        ScopeChange.idempotency_key == idem_key,
                    )
                )
                existing_act = self.db.scalar(
                    select(ApprovalActivity).where(
                        ApprovalActivity.organization_id == payload.organization_id,
                        ApprovalActivity.idempotency_key == idem_key,
                    )
                )
                return ScopeChangeReviewSubmitResponse(
                    scope_change_id=existing_sc.id,
                    approval_id=existing_act.approval_id if existing_act else None,
                    review_status=existing_sc.review_status,
                    created=False,
                    duplicate=True,
                )
            created_sc = True

        approval_id: UUID | None = None
        if payload.create_approval_request:
            try:
                with self.db.begin_nested():
                    approval = Approval(
                        organization_id=payload.organization_id,
                        project_id=project_id,
                        approval_type="SCOPE_CHANGE_REVIEW",
                        title=f"Scope Change Review: {sc.title}"[:255],
                        source_metadata={"scope_change_id": str(sc.id), "severity": sc.severity},
                        status="PENDING",
                    )
                    self.db.add(approval)
                    self.db.flush()
                    approval_id = approval.id
                    self.db.add(
                        ApprovalActivity(
                            organization_id=payload.organization_id,
                            project_id=project_id,
                            approval_id=approval.id,
                            activity_type="REQUESTED",
                            actor_type="AUTOMATION",
                            summary=f"Scope change review requested: {sc.title}"[:300],
                            details_json={"scope_change_id": str(sc.id)},
                            idempotency_key=idem_key,
                            source_workflow=payload.source_workflow,
                        )
                    )
                    self.db.flush()
            except IntegrityError:
                existing_act = self.db.scalar(
                    select(ApprovalActivity).where(
                        ApprovalActivity.organization_id == payload.organization_id,
                        ApprovalActivity.idempotency_key == idem_key,
                    )
                )
                return ScopeChangeReviewSubmitResponse(
                    scope_change_id=sc.id,
                    approval_id=existing_act.approval_id if existing_act else None,
                    review_status=sc.review_status,
                    created=False,
                    duplicate=True,
                )

        self.audit.record_event(
            action="scope_change.review_requested",
            entity_type="scope_change",
            entity_id=sc.id,
            organization_id=payload.organization_id,
            project_id=project_id,
            actor_type="AUTOMATION",
            metadata={"approval_id": str(approval_id) if approval_id else None},
        )
        self.db.commit()
        return ScopeChangeReviewSubmitResponse(
            scope_change_id=sc.id,
            approval_id=approval_id,
            review_status=sc.review_status,
            created=created_sc,
            duplicate=False,
        )

    # ------------------------------------------------------------------
    # 7. Risk Assessment & Escalation History
    # ------------------------------------------------------------------
    def submit_risk_assessment(
        self, project_id: UUID, payload: RiskAssessmentSubmitRequest
    ) -> RiskAssessmentSubmitResponse:
        self._require_project_in_org(project_id, payload.organization_id)
        settings_row = self._get_project_settings_row(payload.organization_id, project_id)
        threshold = settings_row.risk_escalation_threshold if settings_row else 70.0
        esc_enabled = (
            settings_row.automations_enabled and settings_row.risk_escalation_enabled
            if settings_row
            else True
        )
        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None

        history = RiskHistory(
            organization_id=payload.organization_id,
            project_id=project_id,
            overall_risk_score=payload.overall_risk_score,
            risk_level=payload.risk_level,
            factor_breakdown=redact_sensitive_data(payload.factor_breakdown or {}),
            idempotency_key=idem_key,
            recorded_at=utcnow(),
        )
        try:
            with self.db.begin_nested():
                self.db.add(history)
                self.db.flush()
        except IntegrityError:
            existing = self.db.scalar(
                select(RiskHistory).where(
                    RiskHistory.organization_id == payload.organization_id,
                    RiskHistory.idempotency_key == idem_key,
                )
            )
            if existing is None:
                raise
            should_esc = esc_enabled and (
                existing.overall_risk_score >= threshold or existing.risk_level == "CRITICAL"
            )
            return RiskAssessmentSubmitResponse(
                risk_history_id=existing.id,
                created_risk_count=0,
                overall_risk_score=existing.overall_risk_score,
                risk_level=existing.risk_level,
                should_escalate=should_esc,
                escalation_threshold=threshold,
                duplicate=True,
            )

        created_count = 0
        for item in payload.risks:
            if item.requirement_id is not None:
                req = self.db.scalar(
                    select(ProjectRequirement).where(
                        ProjectRequirement.id == item.requirement_id,
                        ProjectRequirement.organization_id == payload.organization_id,
                        ProjectRequirement.project_id == project_id,
                    )
                )
                if req is None:
                    continue
            det = RiskDetection(
                organization_id=payload.organization_id,
                project_id=project_id,
                requirement_id=item.requirement_id,
                risk_type=item.risk_type.upper(),
                category=item.category.upper(),
                severity=item.severity.upper(),
                risk_score=item.risk_score,
                title=item.title[:255],
                description=sanitize_error_message(item.description, max_length=3000),
                recommended_mitigation=sanitize_error_message(
                    item.recommended_mitigation, max_length=2000
                ),
                is_blocker=item.is_blocker,
                contributing_factors=redact_sensitive_data(item.contributing_factors or []),
                evidence_refs=redact_sensitive_data(item.evidence_refs or []),
                status="OPEN",
                detected_at=utcnow(),
            )
            self.db.add(det)
            created_count += 1

        self.audit.record_event(
            action="risk.assessment_ingested",
            entity_type="risk_history",
            entity_id=history.id,
            organization_id=payload.organization_id,
            project_id=project_id,
            actor_type="AUTOMATION",
            metadata={
                "overall_risk_score": payload.overall_risk_score,
                "risk_level": payload.risk_level,
                "created_risk_count": created_count,
                "source_workflow": payload.source_workflow,
            },
        )
        self.db.commit()
        should_escalate = esc_enabled and (
            payload.overall_risk_score >= threshold or payload.risk_level == "CRITICAL"
        )
        return RiskAssessmentSubmitResponse(
            risk_history_id=history.id,
            created_risk_count=created_count,
            overall_risk_score=payload.overall_risk_score,
            risk_level=payload.risk_level,
            should_escalate=should_escalate,
            escalation_threshold=threshold,
            duplicate=False,
        )

    def record_risk_escalation(
        self, project_id: UUID, payload: RiskEscalationCreateRequest
    ) -> tuple[RiskEscalationResponse, bool]:
        self._require_project_in_org(project_id, payload.organization_id)
        if payload.automation_event_id is not None:
            self._require_automation_event_in_org(
                payload.automation_event_id, payload.organization_id
            )
        if payload.risk_detection_id is not None:
            rk = self.db.scalar(
                select(RiskDetection).where(
                    RiskDetection.id == payload.risk_detection_id,
                    RiskDetection.organization_id == payload.organization_id,
                    RiskDetection.project_id == project_id,
                )
            )
            if rk is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Risk detection not found for project.",
                )

        row = RiskEscalation(
            organization_id=payload.organization_id,
            project_id=project_id,
            risk_detection_id=payload.risk_detection_id,
            automation_event_id=payload.automation_event_id,
            severity=payload.severity.upper(),
            risk_score=payload.risk_score,
            escalation_level=payload.escalation_level,
            channel=payload.channel.upper(),
            target_roles=payload.target_roles,
            reason=sanitize_error_message(payload.reason, max_length=2000) or "",
            status="ESCALATED",
            idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
            source_workflow=payload.source_workflow,
            escalated_at=utcnow(),
        )
        try:
            with self.db.begin_nested():
                self.db.add(row)
                self.db.flush()
            self.audit.record_event(
                action="risk.escalated",
                entity_type="risk_escalation",
                entity_id=row.id,
                organization_id=payload.organization_id,
                project_id=project_id,
                actor_type="AUTOMATION",
                metadata={"severity": row.severity, "level": row.escalation_level},
            )
            self.db.commit()
            self.db.refresh(row)
            return RiskEscalationResponse.model_validate(row), False
        except IntegrityError:
            existing = self.db.scalar(
                select(RiskEscalation).where(
                    RiskEscalation.organization_id == payload.organization_id,
                    RiskEscalation.idempotency_key == payload.idempotency_key.strip(),
                )
            )
            return RiskEscalationResponse.model_validate(existing), True

    def list_risk_escalations(
        self, organization_id: UUID, project_id: UUID
    ) -> list[RiskEscalationResponse]:
        self._require_project_in_org(project_id, organization_id)
        rows = list(
            self.db.scalars(
                select(RiskEscalation)
                .where(
                    RiskEscalation.organization_id == organization_id,
                    RiskEscalation.project_id == project_id,
                )
                .order_by(desc(RiskEscalation.escalated_at))
            ).all()
        )
        return [RiskEscalationResponse.model_validate(r) for r in rows]

    def acknowledge_risk_escalation(
        self, organization_id: UUID, escalation_id: UUID, user_id: UUID
    ) -> RiskEscalationResponse:
        row = self.db.scalar(
            select(RiskEscalation).where(
                RiskEscalation.id == escalation_id,
                RiskEscalation.organization_id == organization_id,
            )
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Risk escalation not found."
            )
        row.status = "ACKNOWLEDGED"
        row.acknowledged_by = user_id
        row.acknowledged_at = utcnow()
        self.db.commit()
        self.db.refresh(row)
        return RiskEscalationResponse.model_validate(row)

    # ------------------------------------------------------------------
    # 8. Secure Document Retrieval & Extraction Result Submission
    # ------------------------------------------------------------------
    def _resolve_document_path(self, doc: Document) -> Path | None:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(doc.filename).name)
        candidate = (
            STORAGE_ROOT
            / str(doc.organization_id)
            / str(doc.id)
            / f"v{doc.current_version_number}_{safe_name}"
        )
        if not is_safe_storage_path(STORAGE_ROOT, candidate):
            return None
        return candidate if candidate.is_file() else None

    def get_document_metadata(
        self, organization_id: UUID, document_id: UUID
    ) -> ServiceDocumentMetadataResponse:
        doc = self.db.get(Document, document_id)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
            )
        if doc.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to the specified organization.",
            )
        ps = self._get_project_settings_row(organization_id, doc.project_id)
        if ps is not None and (
            not ps.automations_enabled or not ps.document_extraction_enabled
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated document extraction is disabled for this project.",
            )
        path = self._resolve_document_path(doc)
        return ServiceDocumentMetadataResponse(
            id=doc.id,
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            title=doc.title,
            filename=doc.filename,
            source_type=doc.source_type,
            mime_type=doc.mime_type,
            file_size_bytes=doc.file_size_bytes,
            document_type=doc.document_type,
            processing_status=doc.processing_status,
            current_version_number=doc.current_version_number,
            checksum_sha256=doc.checksum_sha256,
            last_processed_at=doc.last_processed_at,
            content_available=path is not None,
        )

    def get_document_content(
        self, organization_id: UUID, document_id: UUID
    ) -> tuple[bytes, str, str]:
        doc = self.db.get(Document, document_id)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
            )
        if doc.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to the specified organization.",
            )
        ps = self.db.scalar(
            select(ProjectAutomationSettings).where(
                ProjectAutomationSettings.project_id == doc.project_id,
                ProjectAutomationSettings.organization_id == organization_id,
            )
        )
        if ps is not None and (
            not ps.automations_enabled or not ps.document_extraction_enabled
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated document extraction is disabled for this project.",
            )
        path = self._resolve_document_path(doc)
        if path is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document content is not available for retrieval.",
            )
        safe_filename = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(doc.filename).name)
        mime_type = doc.mime_type or "application/octet-stream"
        return path.read_bytes(), safe_filename, mime_type

    def submit_document_extraction_results(
        self, document_id: UUID, payload: DocumentExtractionResultRequest
    ) -> DocumentExtractionResultResponse:
        doc = self.db.get(Document, document_id)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
            )
        if doc.organization_id != payload.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to the specified organization.",
            )
        ps = self._get_project_settings_row(payload.organization_id, doc.project_id)
        if ps is not None and (
            not ps.automations_enabled or not ps.document_extraction_enabled
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated document extraction is disabled for this project.",
            )

        now = utcnow()
        version = self.db.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == doc.id,
                DocumentVersion.version_number == doc.current_version_number,
            )
        )
        if version is None:
            checksum = (
                doc.checksum_sha256
                or hashlib.sha256((payload.extracted_text or doc.filename).encode("utf-8")).hexdigest()
            )
            version = DocumentVersion(
                organization_id=doc.organization_id,
                project_id=doc.project_id,
                document_id=doc.id,
                version_number=doc.current_version_number,
                checksum_sha256=checksum,
                word_count=0,
            )
            self.db.add(version)
            self.db.flush()

        # P1: Persistent, unlimited, concurrency-safe idempotency via document_extraction_records
        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None
        extract_rec: DocumentExtractionRecord | None = None
        if idem_key:
            existing_rec = self.db.scalar(
                select(DocumentExtractionRecord).where(
                    DocumentExtractionRecord.organization_id == doc.organization_id,
                    DocumentExtractionRecord.idempotency_key == idem_key,
                )
            )
            if existing_rec is not None:
                return DocumentExtractionResultResponse(
                    document_id=existing_rec.document_id,
                    version_number=version.version_number,
                    processing_status=existing_rec.status,
                    chunks_stored=0,
                    suggestions_created=0,
                    job_id=existing_rec.job_id or existing_rec.id,
                    duplicate=True,
                )
            extract_rec = DocumentExtractionRecord(
                organization_id=doc.organization_id,
                project_id=doc.project_id,
                document_id=doc.id,
                document_version_id=version.id,
                idempotency_key=idem_key,
                status=payload.status,
                chunks_stored=0,
                suggestions_created=0,
                source_workflow=payload.source_workflow,
                created_at=now,
            )
            try:
                with self.db.begin_nested():
                    self.db.add(extract_rec)
                    self.db.flush()
            except IntegrityError:
                existing_rec = self.db.scalar(
                    select(DocumentExtractionRecord).where(
                        DocumentExtractionRecord.organization_id == doc.organization_id,
                        DocumentExtractionRecord.idempotency_key == idem_key,
                    )
                )
                return DocumentExtractionResultResponse(
                    document_id=existing_rec.document_id if existing_rec else doc.id,
                    version_number=version.version_number,
                    processing_status=existing_rec.status if existing_rec else doc.processing_status,
                    chunks_stored=0,
                    suggestions_created=0,
                    job_id=(existing_rec.job_id or existing_rec.id) if existing_rec else doc.id,
                    duplicate=True,
                )

        prev_attempts = int(
            self.db.scalar(
                select(func.count(DocumentProcessingJob.id)).where(
                    DocumentProcessingJob.document_id == doc.id
                )
            )
            or 0
        )
        job = DocumentProcessingJob(
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            document_id=doc.id,
            document_version_id=version.id,
            status=payload.status,
            attempt_count=prev_attempts + 1,
            error_message=sanitize_error_message(payload.error_message),
            started_at=now,
            completed_at=now,
        )
        self.db.add(job)
        self.db.flush()

        chunks_stored = 0
        suggestions_created = 0
        if payload.status == "COMPLETED":
            if payload.document_type:
                doc.document_type = payload.document_type.upper()
            if payload.classification_confidence is not None:
                doc.classification_confidence = payload.classification_confidence
            if payload.extracted_text is not None:
                version.raw_text = payload.extracted_text
                version.normalized_text = payload.extracted_text.strip()
                version.word_count = len(payload.extracted_text.split())
            if payload.page_count is not None:
                version.page_count = payload.page_count

            if payload.chunks:
                existing_chunks = list(
                    self.db.scalars(
                        select(DocumentChunk).where(
                            DocumentChunk.document_version_id == version.id
                        )
                    ).all()
                )
                for ec in existing_chunks:
                    self.db.delete(ec)
                self.db.flush()
                seen_idx: set[int] = set()
                for ch in payload.chunks:
                    if ch.chunk_index in seen_idx:
                        continue
                    seen_idx.add(ch.chunk_index)
                    self.db.add(
                        DocumentChunk(
                            organization_id=doc.organization_id,
                            project_id=doc.project_id,
                            document_id=doc.id,
                            document_version_id=version.id,
                            chunk_index=ch.chunk_index,
                            page_number=ch.page_number,
                            section_title=ch.section_title,
                            content=ch.content,
                            token_count=ch.token_count or max(1, len(ch.content.split())),
                        )
                    )
                    chunks_stored += 1

            # Store extracted requirements as reviewable AI suggestions (NEVER modify approved requirements).
            for s in payload.requirement_suggestions:
                self.db.add(
                    RequirementAISuggestion(
                        organization_id=doc.organization_id,
                        project_id=doc.project_id,
                        source_document_id=doc.id,
                        suggested_title=s.suggested_title[:255],
                        requirement_type=s.requirement_type.upper(),
                        intent=s.intent,
                        acceptance_criteria=s.acceptance_criteria,
                        ambiguities=s.ambiguities,
                        dependencies=s.dependencies,
                        deliverables=s.deliverables,
                        constraints=s.constraints,
                        confidence_score=s.confidence_score,
                        review_status="PENDING_REVIEW",
                    )
                )
                suggestions_created += 1

            doc.processing_status = "COMPLETED"
            doc.processing_error = None
            doc.last_processed_at = now
        else:
            doc.processing_status = "FAILED"
            doc.processing_error = sanitize_error_message(payload.error_message)

        if extract_rec is not None:
            extract_rec.job_id = job.id
            extract_rec.chunks_stored = chunks_stored
            extract_rec.suggestions_created = suggestions_created
            extract_rec.status = doc.processing_status

        if payload.source_workflow:
            meta = dict(version.metadata_json or {})
            meta["last_extraction_workflow"] = payload.source_workflow
            version.metadata_json = meta

        self.audit.record_event(
            action="document.extraction_submitted",
            entity_type="document",
            entity_id=doc.id,
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            actor_type="AUTOMATION",
            metadata={
                "status": payload.status,
                "chunks_stored": chunks_stored,
                "suggestions_created": suggestions_created,
            },
        )
        self.db.commit()
        return DocumentExtractionResultResponse(
            document_id=doc.id,
            version_number=version.version_number,
            processing_status=doc.processing_status,
            chunks_stored=chunks_stored,
            suggestions_created=suggestions_created,
            job_id=job.id,
            duplicate=False,
        )

    # ------------------------------------------------------------------
    # 9. GitHub Activity Recording
    # ------------------------------------------------------------------
    def ingest_github_activity(
        self, project_id: UUID, payload: GitHubActivityIngestRequest
    ) -> GitHubActivityIngestResponse:
        self._require_project_in_org(project_id, payload.organization_id)
        ps = self._get_project_settings_row(payload.organization_id, project_id)
        if ps is not None and (not ps.automations_enabled or not ps.github_sync_enabled):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated GitHub sync is disabled for this project.",
            )
        if payload.github_repository_id is not None:
            repo = self.db.get(GitHubRepository, payload.github_repository_id)
            if repo is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced GitHub repository not found.",
                )
            if repo.organization_id != payload.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Referenced GitHub repository does not belong to the specified organization.",
                )

        now = utcnow()
        prs_upserted = 0
        events_inserted = 0
        events_skipped = 0

        for pr_in in payload.pull_requests:
            existing_pr = self.db.scalar(
                select(PullRequest).where(
                    PullRequest.project_id == project_id,
                    PullRequest.repository_name == pr_in.repository_name,
                    PullRequest.external_pr_number == pr_in.external_pr_number,
                )
            )
            if existing_pr is None:
                new_pr = PullRequest(
                    organization_id=payload.organization_id,
                    project_id=project_id,
                    github_repository_id=payload.github_repository_id,
                    external_pr_id=pr_in.external_pr_id,
                    external_pr_number=pr_in.external_pr_number,
                    repository_name=pr_in.repository_name,
                    title=pr_in.title[:300],
                    author_handle=pr_in.author_handle,
                    status=pr_in.status.upper(),
                    draft=pr_in.draft,
                    base_branch=pr_in.base_branch,
                    head_branch=pr_in.head_branch,
                    url=pr_in.url,
                    opened_at=pr_in.opened_at,
                    closed_at=pr_in.closed_at,
                    merged_at=pr_in.merged_at,
                    last_synced_at=now,
                )
                try:
                    with self.db.begin_nested():
                        self.db.add(new_pr)
                        self.db.flush()
                except IntegrityError:
                    existing_pr = self.db.scalar(
                        select(PullRequest).where(
                            PullRequest.project_id == project_id,
                            PullRequest.repository_name == pr_in.repository_name,
                            PullRequest.external_pr_number == pr_in.external_pr_number,
                        )
                    )
                    if existing_pr is not None:
                        existing_pr.title = pr_in.title[:300]
                        existing_pr.status = pr_in.status.upper()
                        existing_pr.draft = pr_in.draft
                        existing_pr.closed_at = pr_in.closed_at or existing_pr.closed_at
                        existing_pr.merged_at = pr_in.merged_at or existing_pr.merged_at
                        existing_pr.last_synced_at = now
            else:
                existing_pr.title = pr_in.title[:300]
                existing_pr.status = pr_in.status.upper()
                existing_pr.draft = pr_in.draft
                existing_pr.closed_at = pr_in.closed_at or existing_pr.closed_at
                existing_pr.merged_at = pr_in.merged_at or existing_pr.merged_at
                existing_pr.last_synced_at = now
            prs_upserted += 1

        self.db.flush()

        for ev_in in payload.events:
            dev_ev = DevelopmentEvent(
                organization_id=payload.organization_id,
                project_id=project_id,
                github_repository_id=payload.github_repository_id,
                source_provider="GITHUB",
                event_type=ev_in.event_type.upper(),
                external_id=ev_in.external_id,
                author_identifier=ev_in.author_identifier,
                branch_name=ev_in.branch_name,
                html_url=ev_in.html_url,
                title=ev_in.title[:300],
                payload=redact_sensitive_data(ev_in.payload or {}),
                occurred_at=ev_in.occurred_at,
            )
            try:
                with self.db.begin_nested():
                    self.db.add(dev_ev)
                    self.db.flush()
                events_inserted += 1
            except IntegrityError:
                events_skipped += 1

        sync_log = IntegrationSyncLog(
            organization_id=payload.organization_id,
            project_id=project_id,
            provider="GITHUB",
            sync_mode="N8N_WORKFLOW",
            status="SUCCESS",
            items_synced=prs_upserted + events_inserted,
            details={
                "pull_requests_upserted": prs_upserted,
                "events_inserted": events_inserted,
                "events_skipped_duplicate": events_skipped,
                "source_workflow": payload.source_workflow,
            },
            started_at=now,
            completed_at=utcnow(),
        )
        self.db.add(sync_log)
        self.db.commit()
        return GitHubActivityIngestResponse(
            project_id=project_id,
            pull_requests_upserted=prs_upserted,
            events_inserted=events_inserted,
            events_skipped_duplicate=events_skipped,
            sync_log_id=sync_log.id,
        )

    # ------------------------------------------------------------------
    # 10. Jira Mappings & Synchronization
    # ------------------------------------------------------------------
    def get_project_jira_mappings(
        self, organization_id: UUID, project_id: UUID
    ) -> list[ServiceJiraMappingItem]:
        self._require_project_in_org(project_id, organization_id)
        rows = self.db.execute(
            select(JiraProjectMapping, JiraConnection)
            .outerjoin(
                JiraConnection, JiraConnection.id == JiraProjectMapping.jira_connection_id
            )
            .where(
                JiraProjectMapping.organization_id == organization_id,
                JiraProjectMapping.project_id == project_id,
            )
        ).all()
        # Explicitly exclude any OAuth token columns!
        return [
            ServiceJiraMappingItem(
                mapping_id=mapping.id,
                jira_connection_id=mapping.jira_connection_id,
                jira_project_id=mapping.jira_project_id,
                jira_project_key=mapping.jira_project_key,
                jira_project_name=mapping.jira_project_name,
                site_url=conn.site_url if conn else None,
                cloud_id=conn.cloud_id if conn else None,
                sync_enabled=mapping.sync_enabled,
                last_synced_at=mapping.last_synced_at,
                last_sync_status=mapping.last_sync_status,
            )
            for mapping, conn in rows
        ]

    def ingest_jira_sync_results(
        self, project_id: UUID, payload: JiraSyncIngestRequest
    ) -> JiraSyncIngestResponse:
        self._require_project_in_org(project_id, payload.organization_id)
        ps = self._get_project_settings_row(payload.organization_id, project_id)
        if ps is not None and (not ps.automations_enabled or not ps.jira_sync_enabled):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated Jira sync is disabled for this project.",
            )
        now = utcnow()
        mapping: JiraProjectMapping | None = None
        if payload.mapping_id is not None:
            mapping = self.db.scalar(
                select(JiraProjectMapping).where(
                    JiraProjectMapping.id == payload.mapping_id,
                    JiraProjectMapping.organization_id == payload.organization_id,
                    JiraProjectMapping.project_id == project_id,
                )
            )
            if mapping is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Jira project mapping not found.",
                )

        issues_upserted = 0
        tasks_synced = 0
        if payload.status != "FAILED":
            for item in payload.issues:
                existing = self.db.scalar(
                    select(JiraIssue).where(
                        JiraIssue.project_id == project_id,
                        JiraIssue.issue_key == item.issue_key,
                    )
                )
                if existing is None:
                    new_issue = JiraIssue(
                        organization_id=payload.organization_id,
                        project_id=project_id,
                        jira_connection_id=mapping.jira_connection_id if mapping else None,
                        jira_project_mapping_id=mapping.id if mapping else None,
                        external_issue_id=item.external_issue_id,
                        issue_key=item.issue_key,
                        issue_type=item.issue_type,
                        summary=item.summary[:300],
                        description=item.description,
                        status=item.status,
                        status_category=item.status_category,
                        priority=item.priority,
                        assignee_name=item.assignee_name,
                        assignee_email=item.assignee_email,
                        reporter_name=item.reporter_name,
                        epic_key=item.epic_key,
                        sprint_name=item.sprint_name,
                        labels=item.labels,
                        components=item.components,
                        external_url=item.external_url,
                        external_created_at=item.external_created_at,
                        external_updated_at=item.external_updated_at,
                        last_synced_at=now,
                    )
                    try:
                        with self.db.begin_nested():
                            self.db.add(new_issue)
                            self.db.flush()
                    except IntegrityError:
                        existing = self.db.scalar(
                            select(JiraIssue).where(
                                JiraIssue.project_id == project_id,
                                JiraIssue.issue_key == item.issue_key,
                            )
                        )
                        if existing is not None:
                            existing.summary = item.summary[:300]
                            existing.description = item.description
                            existing.issue_type = item.issue_type
                            existing.status = item.status
                            existing.status_category = item.status_category
                            existing.priority = item.priority
                            existing.assignee_name = item.assignee_name
                            existing.assignee_email = item.assignee_email
                            existing.last_synced_at = now
                else:
                    existing.summary = item.summary[:300]
                    existing.description = item.description
                    existing.issue_type = item.issue_type
                    existing.status = item.status
                    existing.status_category = item.status_category
                    existing.priority = item.priority
                    existing.assignee_name = item.assignee_name
                    existing.assignee_email = item.assignee_email
                    existing.reporter_name = item.reporter_name
                    existing.epic_key = item.epic_key
                    existing.sprint_name = item.sprint_name
                    existing.labels = item.labels
                    existing.components = item.components
                    existing.external_url = item.external_url or existing.external_url
                    existing.external_updated_at = item.external_updated_at
                    existing.last_synced_at = now
                issues_upserted += 1

                task = self.db.scalar(
                    select(ProjectTask).where(
                        ProjectTask.project_id == project_id,
                        ProjectTask.organization_id == payload.organization_id,
                        ProjectTask.external_key == item.issue_key,
                    )
                )
                task_status = _map_jira_status_to_task_status(item.status_category, item.status)
                if task is None:
                    new_task = ProjectTask(
                        organization_id=payload.organization_id,
                        project_id=project_id,
                        external_key=item.issue_key,
                        title=item.summary[:255],
                        description=item.description,
                        status=task_status,
                        assignee_email=item.assignee_email,
                        due_date=item.due_date,
                    )
                    try:
                        with self.db.begin_nested():
                            self.db.add(new_task)
                            self.db.flush()
                    except IntegrityError:
                        task = self.db.scalar(
                            select(ProjectTask).where(
                                ProjectTask.project_id == project_id,
                                ProjectTask.external_key == item.issue_key,
                            )
                        )
                        if task is not None:
                            task.title = item.summary[:255]
                            task.description = item.description
                            task.status = task_status
                            task.assignee_email = item.assignee_email
                            if item.due_date is not None:
                                task.due_date = item.due_date
                else:
                    task.title = item.summary[:255]
                    task.description = item.description
                    task.status = task_status
                    task.assignee_email = item.assignee_email
                    if item.due_date is not None:
                        task.due_date = item.due_date
                tasks_synced += 1

        if mapping is not None:
            mapping.last_synced_at = now
            mapping.last_sync_status = payload.status
            mapping.last_sync_error = sanitize_error_message(payload.error_message)

        sync_log = IntegrationSyncLog(
            organization_id=payload.organization_id,
            project_id=project_id,
            provider="JIRA",
            sync_mode="N8N_WORKFLOW",
            status=payload.status,
            items_synced=issues_upserted,
            details={
                "mapping_id": str(mapping.id) if mapping else None,
                "tasks_synced": tasks_synced,
                "source_workflow": payload.source_workflow,
            },
            error_message=sanitize_error_message(payload.error_message),
            started_at=now,
            completed_at=utcnow(),
        )
        self.db.add(sync_log)
        self.db.commit()
        return JiraSyncIngestResponse(
            project_id=project_id,
            mapping_id=mapping.id if mapping else None,
            issues_upserted=issues_upserted,
            tasks_synced=tasks_synced,
            sync_log_id=sync_log.id,
            status=payload.status,
        )

    # ------------------------------------------------------------------
    # 11. Project Reporting Data & Report Storage
    # ------------------------------------------------------------------
    def get_project_reporting_data(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectReportingDataResponse:
        project = self._require_project_in_org(project_id, organization_id)
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement).where(
                    ProjectRequirement.organization_id == organization_id,
                    ProjectRequirement.project_id == project_id,
                )
            ).all()
        )
        ev_items = list(
            self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.organization_id == organization_id,
                    RequirementEvidence.project_id == project_id,
                )
            ).all()
        )
        drifts = list(
            self.db.scalars(
                select(ScopeChange).where(
                    ScopeChange.organization_id == organization_id,
                    ScopeChange.project_id == project_id,
                )
            ).all()
        )
        risks = list(
            self.db.scalars(
                select(RiskDetection).where(
                    RiskDetection.organization_id == organization_id,
                    RiskDetection.project_id == project_id,
                )
            ).all()
        )
        approvals = list(
            self.db.scalars(
                select(Approval).where(
                    Approval.organization_id == organization_id,
                    Approval.project_id == project_id,
                )
            ).all()
        )
        pr_count = int(
            self.db.scalar(
                select(func.count(PullRequest.id)).where(
                    PullRequest.organization_id == organization_id,
                    PullRequest.project_id == project_id,
                )
            )
            or 0
        )
        jira_count = int(
            self.db.scalar(
                select(func.count(JiraIssue.id)).where(
                    JiraIssue.organization_id == organization_id,
                    JiraIssue.project_id == project_id,
                )
            )
            or 0
        )
        doc_count = int(
            self.db.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == organization_id,
                    Document.project_id == project_id,
                )
            )
            or 0
        )
        dev_ev_count = int(
            self.db.scalar(
                select(func.count(DevelopmentEvent.id)).where(
                    DevelopmentEvent.organization_id == organization_id,
                    DevelopmentEvent.project_id == project_id,
                )
            )
            or 0
        )

        reqs_with_ev = {e.requirement_id for e in ev_items if e.review_status != "REJECTED"}
        open_risks = [r for r in risks if r.status in {"OPEN", "MITIGATING"}]
        open_drifts = [d for d in drifts if d.review_status != "DISMISSED"]
        pending_approvals = [a for a in approvals if a.status == "PENDING"]
        verified_reqs = [r for r in reqs if r.current_status == "VERIFIED"]

        metrics = {
            "total_requirements": len(reqs),
            "verified_requirements": len(verified_reqs),
            "requirements_with_evidence": len(reqs_with_ev),
            "requirements_without_evidence": max(0, len(reqs) - len(reqs_with_ev)),
            "evidence_coverage_pct": (
                round((len(reqs_with_ev) / len(reqs)) * 100.0, 1) if reqs else 0.0
            ),
            "open_scope_drift_findings": len(open_drifts),
            "open_risks": len(open_risks),
            "critical_risks": sum(1 for r in open_risks if r.severity == "CRITICAL"),
            "pending_approvals": len(pending_approvals),
            "pull_requests_synced": pr_count,
            "jira_issues_synced": jira_count,
            "documents_ingested": doc_count,
            "development_events_total": dev_ev_count,
        }
        refs: list[dict[str, Any]] = []
        for r in reqs[:10]:
            refs.append({"type": "requirement", "code": r.requirement_code, "title": r.title})
        for d in open_drifts[:10]:
            refs.append({"type": "scope_drift", "title": d.title, "severity": d.severity})
        for rk in open_risks[:10]:
            refs.append({"type": "risk", "title": rk.title, "severity": rk.severity})

        return ProjectReportingDataResponse(
            organization_id=organization_id,
            project_id=project_id,
            project_name=project.name,
            project_status=project.status,
            priority=project.priority,
            target_date=project.target_date,
            generated_at=utcnow(),
            metrics=metrics,
            source_references=refs,
        )

    def _render_report_pdf_bytes(self, report: GeneratedReport, notes_text: str | None) -> bytes:
        buf = io.BytesIO()
        pdf = canvas.Canvas(buf, pagesize=letter)
        width, height = letter
        y = height - 54
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(48, y, "REQSORA Governance Report")
        y -= 22
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(48, y, (report.title or "Report")[:90])
        y -= 18
        pdf.setFont("Helvetica", 9)
        pdf.drawString(
            48,
            y,
            f"Type: {report.report_type}   Generated At: {report.generated_at.isoformat()}",
        )
        y -= 24
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, "Summary Metrics")
        y -= 16
        pdf.setFont("Helvetica", 10)
        for key, val in (report.summary_json or {}).items():
            pdf.drawString(56, y, f"- {key.replace('_', ' ').title()}: {val}"[:95])
            y -= 14
            if y < 72:
                pdf.showPage()
                y = height - 54
                pdf.setFont("Helvetica", 10)
        if notes_text:
            y -= 10
            pdf.setFont("Helvetica-Bold", 11)
            pdf.drawString(48, y, "Narrative")
            y -= 15
            pdf.setFont("Helvetica", 9)
            for line in notes_text.splitlines()[:80]:
                pdf.drawString(56, y, line[:95])
                y -= 12
                if y < 60:
                    pdf.showPage()
                    y = height - 54
                    pdf.setFont("Helvetica", 9)
        pdf.save()
        return buf.getvalue()

    def store_generated_report(
        self, project_id: UUID, payload: ServiceReportStoreRequest
    ) -> ServiceReportStoreResponse:
        self._require_project_in_org(project_id, payload.organization_id)
        ps = self._get_project_settings_row(payload.organization_id, project_id)
        if ps is not None and (not ps.automations_enabled or not ps.reporting_enabled):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automated reporting is disabled for this project.",
            )
        now = utcnow()
        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None

        report = GeneratedReport(
            organization_id=payload.organization_id,
            project_id=project_id,
            report_type=payload.report_type,
            title=sanitize_error_message(payload.title, max_length=255) or "Automated Report",
            summary_json=redact_sensitive_data(payload.summary_json or {}),
            source_references=redact_sensitive_data(payload.source_references or []),
            idempotency_key=idem_key,
            content_format=payload.content_format,
            source_workflow=payload.source_workflow,
            generated_at=now,
        )
        try:
            with self.db.begin_nested():
                self.db.add(report)
                self.db.flush()
        except IntegrityError:
            existing = self.db.scalar(
                select(GeneratedReport).where(
                    GeneratedReport.organization_id == payload.organization_id,
                    GeneratedReport.idempotency_key == idem_key,
                )
            )
            return ServiceReportStoreResponse(
                report_id=existing.id,
                organization_id=existing.organization_id,
                project_id=existing.project_id or project_id,
                report_type=existing.report_type,
                title=existing.title,
                content_format=existing.content_format,
                has_stored_artifact=bool(existing.storage_path),
                duplicate=True,
                generated_at=existing.generated_at,
            )

        sanitized_artifact = (
            sanitize_error_message(payload.artifact_text, max_length=500000)
            if payload.artifact_text
            else None
        )
        if payload.content_format == "PDF":
            # P2: Always produce genuine PDF binary bytes (never write plain text with .pdf)
            base_dir = self._report_storage_dir()
            target_dir = base_dir / str(payload.organization_id) / str(project_id)
            target_path = target_dir / f"{report.id}.pdf"
            if not is_safe_storage_path(base_dir, target_path):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid report storage path.",
                )
            pdf_bytes = self._render_report_pdf_bytes(report, sanitized_artifact)
            target_dir.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(pdf_bytes)
            report.storage_backend = "LOCAL"
            report.storage_path = str(target_path.relative_to(base_dir))
        elif sanitized_artifact:
            base_dir = self._report_storage_dir()
            ext = {
                "MARKDOWN": ".md",
                "HTML": ".html",
                "JSON": ".json",
            }.get(payload.content_format, ".txt")
            target_dir = base_dir / str(payload.organization_id) / str(project_id)
            target_path = target_dir / f"{report.id}{ext}"
            if not is_safe_storage_path(base_dir, target_path):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid report storage path.",
                )
            target_dir.mkdir(parents=True, exist_ok=True)
            target_path.write_text(sanitized_artifact, encoding="utf-8")
            report.storage_backend = "LOCAL"
            report.storage_path = str(target_path.relative_to(base_dir))

        self.audit.record_event(
            action="report.stored_by_automation",
            entity_type="generated_report",
            entity_id=report.id,
            organization_id=payload.organization_id,
            project_id=project_id,
            actor_type="AUTOMATION",
            metadata={"report_type": report.report_type, "format": report.content_format},
        )
        self.db.commit()
        self.db.refresh(report)
        return ServiceReportStoreResponse(
            report_id=report.id,
            organization_id=report.organization_id,
            project_id=project_id,
            report_type=report.report_type,
            title=report.title,
            content_format=report.content_format,
            has_stored_artifact=bool(report.storage_path),
            duplicate=False,
            generated_at=report.generated_at,
        )

    def get_report_artifact(
        self, organization_id: UUID, report_id: UUID
    ) -> tuple[bytes, str, str]:
        report = self.db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.id == report_id,
                GeneratedReport.organization_id == organization_id,
            )
        )
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found."
            )
        if not report.storage_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No stored artifact exists for this report.",
            )
        base_dir = self._report_storage_dir()
        target_path = base_dir / report.storage_path
        if not is_safe_storage_path(base_dir, target_path) or not target_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report artifact file is unavailable.",
            )
        media_map = {
            ".pdf": "application/pdf",
            ".md": "text/markdown; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".json": "application/json",
        }
        ext = target_path.suffix.lower()
        return (
            target_path.read_bytes(),
            f"reqsora_{report.report_type.lower()}_{str(report.id)[:8]}{ext}",
            media_map.get(ext, "application/octet-stream"),
        )

    # ------------------------------------------------------------------
    # 12. Retry Queue, Backoff, Attempt History & Dead-Letter Handling
    # ------------------------------------------------------------------
    def list_retry_eligible_events(
        self,
        *,
        organization_id: UUID | None = None,
        limit: int = 25,
        claim: bool = False,
        worker_id: str = "n8n-retry-worker",
    ) -> list[OutboxEventItem]:
        now = utcnow()
        stmt = select(AutomationEvent).where(
            AutomationEvent.status == "RETRYING",
            or_(
                AutomationEvent.next_retry_at.is_(None),
                AutomationEvent.next_retry_at <= now,
            ),
            AutomationEvent.retry_count < AutomationEvent.max_attempts,
        )
        if organization_id is not None:
            stmt = stmt.where(AutomationEvent.organization_id == organization_id)
        rows = list(
            self.db.scalars(
                stmt.order_by(AutomationEvent.next_retry_at.asc()).limit(limit)
            ).all()
        )
        if not claim:
            return [OutboxEventItem.model_validate(e) for e in rows]

        lease_until = now + timedelta(seconds=self.settings.N8N_EVENT_LEASE_SECONDS)
        claimed: list[OutboxEventItem] = []
        for ev in rows:
            res = self.db.execute(
                update(AutomationEvent)
                .where(
                    AutomationEvent.id == ev.id,
                    AutomationEvent.status == "RETRYING",
                    or_(
                        AutomationEvent.next_retry_at.is_(None),
                        AutomationEvent.next_retry_at <= now,
                    ),
                    AutomationEvent.retry_count < AutomationEvent.max_attempts,
                )
                .values(
                    status="RESERVED",
                    locked_by=worker_id[:160],
                    locked_at=now,
                    lease_expires_at=lease_until,
                    updated_at=now,
                ),
                execution_options={"synchronize_session": False},
            )
            if res.rowcount == 1:
                self.db.refresh(ev)
                claimed.append(OutboxEventItem.model_validate(ev))
        self.db.commit()
        return claimed

    def record_retry_result(
        self,
        event_id: UUID,
        payload: RetryResultRequest,
        *,
        force_dead_letter: bool = False,
    ) -> RetryResultResponse:
        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == payload.organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        # P1: Prevent mutating terminal states via retry results
        if ev.status in {"DELIVERED", "DEAD_LETTER", "SKIPPED"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot record retry result for terminal event status '{ev.status}'.",
            )
        now = utcnow()
        next_retry_count = ev.retry_count + 1
        existing_attempt: AutomationRetryAttempt | None = None
        if payload.attempt_id is not None:
            existing_attempt = self.db.scalar(
                select(AutomationRetryAttempt).where(
                    AutomationRetryAttempt.id == payload.attempt_id,
                    AutomationRetryAttempt.automation_event_id == ev.id,
                    AutomationRetryAttempt.organization_id == payload.organization_id,
                )
            )
            if existing_attempt is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Retry attempt not found for this event and organization.",
                )
            attempt_num = existing_attempt.attempt_number
        else:
            max_attempt_logged = int(
                self.db.scalar(
                    select(func.max(AutomationRetryAttempt.attempt_number)).where(
                        AutomationRetryAttempt.automation_event_id == ev.id
                    )
                )
                or 0
            )
            attempt_num = max(max_attempt_logged + 1, next_retry_count)
        safe_err = sanitize_error_message(payload.error_message)
        ev.retry_count = next_retry_count
        ev.locked_by = None
        ev.lease_expires_at = None

        backoff_seconds: int | None = None
        next_retry_at = None
        dead_lettered = False

        if payload.succeeded:
            ev.status = "DELIVERED"
            ev.completed_at = now
            ev.last_error = None
            ev.last_error_code = None
            ev.next_retry_at = None
            attempt_status = "SUCCEEDED"
        elif force_dead_letter or next_retry_count >= ev.max_attempts:
            ev.status = "DEAD_LETTER"
            ev.dead_lettered_at = now
            ev.last_error_code = payload.error_code or "MAX_ATTEMPTS_EXCEEDED"
            ev.last_error = safe_err
            ev.next_retry_at = None
            dead_lettered = True
            attempt_status = "DEAD_LETTERED"
        else:
            backoff_seconds = self._calculate_backoff_seconds(next_retry_count)
            next_retry_at = now + timedelta(seconds=backoff_seconds)
            ev.status = "RETRYING"
            ev.last_error_code = payload.error_code or "TRANSIENT_FAILURE"
            ev.last_error = safe_err
            ev.next_retry_at = next_retry_at
            attempt_status = "FAILED"

        if existing_attempt is not None:
            existing_attempt.status = attempt_status
            existing_attempt.error_code = payload.error_code
            existing_attempt.error_message = safe_err
            existing_attempt.backoff_seconds = backoff_seconds
            existing_attempt.next_retry_at = next_retry_at
            existing_attempt.workflow_name = (
                payload.workflow_name or existing_attempt.workflow_name or ev.source_workflow
            )
            existing_attempt.execution_id = payload.execution_id or existing_attempt.execution_id
            existing_attempt.completed_at = now
            attempt = existing_attempt
        else:
            attempt = AutomationRetryAttempt(
                organization_id=ev.organization_id,
                automation_event_id=ev.id,
                attempt_number=attempt_num,
                status=attempt_status,
                error_code=payload.error_code,
                error_message=safe_err,
                backoff_seconds=backoff_seconds,
                next_retry_at=next_retry_at,
                workflow_name=payload.workflow_name or ev.source_workflow,
                execution_id=payload.execution_id,
                started_at=ensure_utc(ev.locked_at) or now,
                completed_at=now,
            )
            self.db.add(attempt)
        self.db.commit()
        self.db.refresh(ev)
        self.db.refresh(attempt)
        return RetryResultResponse(
            event_id=ev.id,
            status=ev.status,
            retry_count=ev.retry_count,
            max_attempts=ev.max_attempts,
            backoff_seconds=backoff_seconds,
            next_retry_at=next_retry_at,
            dead_lettered=dead_lettered,
            attempt_id=attempt.id,
        )

    def list_dead_letter_events(
        self, organization_id: UUID | None = None, *, limit: int = 50
    ) -> list[OutboxEventItem]:
        stmt = select(AutomationEvent).where(AutomationEvent.status == "DEAD_LETTER")
        if organization_id is not None:
            stmt = stmt.where(AutomationEvent.organization_id == organization_id)
        rows = list(
            self.db.scalars(
                stmt.order_by(desc(AutomationEvent.created_at)).limit(limit)
            ).all()
        )
        return [OutboxEventItem.model_validate(e) for e in rows]

    def requeue_dead_letter_event(
        self, organization_id: UUID, event_id: UUID, *, actor_user_id: UUID | None = None
    ) -> OutboxEventItem:
        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        if ev.status != "DEAD_LETTER":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only DEAD_LETTER events can be requeued via this endpoint.",
            )
        ev.status = "PENDING"
        ev.retry_count = 0
        ev.dead_lettered_at = None
        ev.next_retry_at = None
        ev.locked_by = None
        ev.lease_expires_at = None
        self.audit.record_event(
            action="automation.dead_letter_requeued",
            entity_type="automation_event",
            entity_id=ev.id,
            organization_id=organization_id,
            project_id=ev.project_id,
            actor_type="USER" if actor_user_id else "AUTOMATION",
            actor_id=actor_user_id,
        )
        self.db.commit()
        self.db.refresh(ev)
        return OutboxEventItem.model_validate(ev)

    def list_retry_attempts(
        self, organization_id: UUID, event_id: UUID
    ) -> list[RetryAttemptResponse]:
        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        rows = list(
            self.db.scalars(
                select(AutomationRetryAttempt)
                .where(
                    AutomationRetryAttempt.automation_event_id == event_id,
                    AutomationRetryAttempt.organization_id == organization_id,
                )
                .order_by(AutomationRetryAttempt.attempt_number.asc())
            ).all()
        )
        return [RetryAttemptResponse.model_validate(r) for r in rows]

    # ------------------------------------------------------------------
    # 13. Centralized Automation Error Reporting
    # ------------------------------------------------------------------
    def report_error(
        self, payload: AutomationErrorReportRequest
    ) -> AutomationErrorLogResponse:
        if payload.organization_id is not None:
            self._ensure_org_exists(payload.organization_id)
        if payload.project_id is not None:
            if payload.organization_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="organization_id is required when project_id is provided.",
                )
            self._require_project_in_org(payload.project_id, payload.organization_id)
        if payload.automation_event_id is not None:
            if payload.organization_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="organization_id is required when automation_event_id is provided.",
                )
            self._require_automation_event_in_org(
                payload.automation_event_id, payload.organization_id
            )

        now = utcnow()
        safe_msg = sanitize_error_message(payload.message, max_length=2000) or "Unknown error"
        safe_ctx = redact_sensitive_data(payload.context or {})
        dedup_key = payload.dedup_key.strip() if payload.dedup_key else None

        # P0: Org-scoped deduplication lookup (never read/mutate another tenant's row)
        def _find_existing_error() -> AutomationErrorLog | None:
            if not dedup_key:
                return None
            if payload.organization_id is None:
                return self.db.scalar(
                    select(AutomationErrorLog).where(
                        AutomationErrorLog.organization_id.is_(None),
                        AutomationErrorLog.dedup_key == dedup_key,
                    )
                )
            return self.db.scalar(
                select(AutomationErrorLog).where(
                    AutomationErrorLog.organization_id == payload.organization_id,
                    AutomationErrorLog.dedup_key == dedup_key,
                )
            )

        existing_pre = _find_existing_error()
        if existing_pre is not None:
            existing_pre.occurrence_count += 1
            existing_pre.last_seen_at = now
            existing_pre.sanitized_message = safe_msg
            existing_pre.execution_id = payload.execution_id or existing_pre.execution_id
            existing_pre.is_resolved = False
            self.db.commit()
            self.db.refresh(existing_pre)
            return AutomationErrorLogResponse.model_validate(existing_pre)

        row = AutomationErrorLog(
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            automation_event_id=payload.automation_event_id,
            workflow_name=payload.workflow_name[:160],
            workflow_id=payload.workflow_id[:120] if payload.workflow_id else None,
            node_name=payload.node_name[:160] if payload.node_name else None,
            execution_id=payload.execution_id[:160] if payload.execution_id else None,
            error_code=payload.error_code[:80],
            severity=payload.severity.upper(),
            sanitized_message=safe_msg,
            context_json=safe_ctx,
            dedup_key=dedup_key,
            occurrence_count=1,
            first_seen_at=now,
            last_seen_at=now,
        )
        try:
            with self.db.begin_nested():
                self.db.add(row)
                self.db.flush()
            self.db.commit()
            self.db.refresh(row)
            return AutomationErrorLogResponse.model_validate(row)
        except IntegrityError:
            existing = _find_existing_error()
            if existing is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Error deduplication conflict.",
                )
            existing.occurrence_count += 1
            existing.last_seen_at = now
            existing.sanitized_message = safe_msg
            existing.execution_id = payload.execution_id or existing.execution_id
            existing.is_resolved = False
            self.db.commit()
            self.db.refresh(existing)
            return AutomationErrorLogResponse.model_validate(existing)

    def list_errors(
        self,
        organization_id: UUID,
        *,
        include_resolved: bool = False,
        workflow_name: str | None = None,
        severity: str | None = None,
        limit: int = 50,
    ) -> list[AutomationErrorLogResponse]:
        stmt = select(AutomationErrorLog).where(
            AutomationErrorLog.organization_id == organization_id
        )
        if not include_resolved:
            stmt = stmt.where(AutomationErrorLog.is_resolved.is_(False))
        if workflow_name:
            stmt = stmt.where(AutomationErrorLog.workflow_name == workflow_name)
        if severity:
            stmt = stmt.where(AutomationErrorLog.severity == severity.upper())
        rows = list(
            self.db.scalars(
                stmt.order_by(desc(AutomationErrorLog.last_seen_at)).limit(limit)
            ).all()
        )
        return [AutomationErrorLogResponse.model_validate(r) for r in rows]

    def resolve_error(
        self, organization_id: UUID, error_id: UUID, user_id: UUID
    ) -> AutomationErrorLogResponse:
        row = self.db.scalar(
            select(AutomationErrorLog).where(
                AutomationErrorLog.id == error_id,
                AutomationErrorLog.organization_id == organization_id,
            )
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Error log record not found."
            )
        row.is_resolved = True
        row.resolved_by = user_id
        row.resolved_at = utcnow()
        self.db.commit()
        self.db.refresh(row)
        return AutomationErrorLogResponse.model_validate(row)

    # ------------------------------------------------------------------
    # 14. Additional Service-to-Service Read Helpers (P3)
    # ------------------------------------------------------------------
    def list_project_github_mappings(
        self, organization_id: UUID, project_id: UUID
    ) -> list[ServiceGitHubMappingItem]:
        self._require_project_in_org(project_id, organization_id)
        rows = self.db.execute(
            select(ProjectRepositoryMapping, GitHubRepository)
            .join(
                GitHubRepository,
                GitHubRepository.id == ProjectRepositoryMapping.github_repository_id,
            )
            .where(
                ProjectRepositoryMapping.organization_id == organization_id,
                ProjectRepositoryMapping.project_id == project_id,
            )
        ).all()
        return [
            ServiceGitHubMappingItem(
                mapping_id=mapping.id,
                github_repository_id=repo.id,
                full_name=repo.full_name,
                owner_login=repo.owner_login,
                name=repo.name,
                default_branch=repo.default_branch,
                is_private=repo.is_private,
                sync_enabled=mapping.sync_enabled,
                last_synced_at=mapping.last_synced_at,
                last_sync_status=mapping.last_sync_status,
            )
            for mapping, repo in rows
        ]

    def list_pending_documents(
        self,
        organization_id: UUID,
        *,
        project_id: UUID | None = None,
        limit: int = 50,
    ) -> list[ServicePendingDocumentItem]:
        self._ensure_org_exists(organization_id)
        stmt = select(Document).where(
            Document.organization_id == organization_id,
            Document.processing_status.in_(["PENDING", "FAILED"]),
        )
        if project_id is not None:
            self._require_project_in_org(project_id, organization_id)
            stmt = stmt.where(Document.project_id == project_id)
        rows = list(
            self.db.scalars(stmt.order_by(Document.created_at.asc()).limit(limit)).all()
        )
        return [
            ServicePendingDocumentItem(
                document_id=d.id,
                organization_id=d.organization_id,
                project_id=d.project_id,
                title=d.title,
                filename=d.filename,
                source_type=d.source_type,
                mime_type=d.mime_type,
                file_size_bytes=d.file_size_bytes,
                processing_status=d.processing_status,
                current_version_number=d.current_version_number,
                created_at=d.created_at,
            )
            for d in rows
        ]

    def list_project_requirements_and_evidence(
        self, organization_id: UUID, project_id: UUID
    ) -> ServiceProjectRequirementsResponse:
        self._require_project_in_org(project_id, organization_id)
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement)
                .where(
                    ProjectRequirement.organization_id == organization_id,
                    ProjectRequirement.project_id == project_id,
                )
                .order_by(ProjectRequirement.requirement_code.asc())
            ).all()
        )
        ev_items = list(
            self.db.scalars(
                select(RequirementEvidence)
                .where(
                    RequirementEvidence.organization_id == organization_id,
                    RequirementEvidence.project_id == project_id,
                )
                .order_by(desc(RequirementEvidence.created_at))
            ).all()
        )
        counts: dict[UUID, int] = {}
        for ev in ev_items:
            if ev.review_status != "REJECTED":
                counts[ev.requirement_id] = counts.get(ev.requirement_id, 0) + 1
        return ServiceProjectRequirementsResponse(
            organization_id=organization_id,
            project_id=project_id,
            requirements=[
                ServiceRequirementSummaryItem(
                    requirement_id=r.id,
                    requirement_code=r.requirement_code,
                    title=r.title,
                    current_status=r.current_status,
                    approval_status=r.approval_status,
                    priority=r.priority,
                    evidence_count=counts.get(r.id, 0),
                )
                for r in reqs
            ],
            evidence=[
                ServiceEvidenceSummaryItem(
                    evidence_id=e.id,
                    requirement_id=e.requirement_id,
                    evidence_type=e.evidence_type,
                    source_type=e.source_type,
                    source_identifier=e.source_identifier,
                    evidence_status=e.evidence_status,
                    review_status=e.review_status,
                    confidence_score=e.confidence_score,
                )
                for e in ev_items
            ],
        )

    def get_user_notification_preferences(
        self, organization_id: UUID, user_id: UUID
    ) -> ServiceNotificationPreferenceResponse:
        self._ensure_org_exists(organization_id)
        membership = self.db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == user_id,
            )
        )
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not a member of the specified organization.",
            )
        pref = self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == organization_id,
                NotificationPreference.user_id == user_id,
            )
        )
        if pref is None:
            return ServiceNotificationPreferenceResponse(
                organization_id=organization_id,
                user_id=user_id,
                in_app_enabled=True,
                email_enabled=True,
                slack_enabled=True,
                digest_enabled=False,
                min_severity="INFO",
                muted_event_types=[],
            )
        return ServiceNotificationPreferenceResponse(
            organization_id=organization_id,
            user_id=user_id,
            in_app_enabled=pref.in_app_enabled,
            email_enabled=pref.email_enabled,
            slack_enabled=pref.slack_enabled,
            digest_enabled=pref.digest_enabled,
            min_severity=pref.min_severity,
            muted_event_types=list(pref.muted_event_types or []),
        )

    def emit_deadline_events(
        self, organization_id: UUID, *, window_days: int | None = None
    ) -> dict[str, Any]:
        """Emit deterministic DEADLINE_APPROACHING outbox events without mutating GET reads."""
        from app.services.automation_service import AutomationService

        items = self.list_org_deadlines(organization_id, window_days=window_days)
        auto = AutomationService(self.db, self.settings)
        today_str = date.today().isoformat()
        emitted: list[str] = []
        for item in items:
            ev = auto.emit_event(
                organization_id=organization_id,
                project_id=item.project_id,
                event_type="DEADLINE_APPROACHING",
                entity_type="project",
                entity_id=item.project_id,
                safe_payload={
                    "project_name": item.project_name,
                    "target_date": item.target_date.isoformat() if item.target_date else None,
                    "days_remaining": item.days_remaining,
                    "is_overdue": item.is_overdue,
                    "upcoming_tasks_count": len(item.upcoming_tasks),
                    "overdue_tasks_count": len(item.overdue_tasks),
                },
                dispatch_now=False,
                idempotency_key=f"deadline:{item.project_id}:{today_str}",
            )
            emitted.append(str(ev.id))
        self.db.commit()
        return {"events_count": len(emitted), "event_ids": emitted}

    # ------------------------------------------------------------------
    # 15. Organizations, Projects, Retry Claim/Dispatch & Report Notifications
    # ------------------------------------------------------------------
    def list_organizations(
        self, *, with_active_projects_only: bool = False, limit: int = 100
    ) -> list[ServiceOrganizationItem]:
        orgs = list(
            self.db.scalars(
                select(Organization).order_by(Organization.created_at.asc()).limit(limit)
            ).all()
        )
        result: list[ServiceOrganizationItem] = []
        for org in orgs:
            active_projects = list(
                self.db.scalars(
                    select(Project).where(
                        Project.organization_id == org.id,
                        Project.status.notin_(["COMPLETED", "CANCELLED"]),
                    )
                ).all()
            )
            if with_active_projects_only and not active_projects:
                continue
            disabled_ids = set(
                self.db.scalars(
                    select(ProjectAutomationSettings.project_id).where(
                        ProjectAutomationSettings.organization_id == org.id,
                        ProjectAutomationSettings.automations_enabled.is_(False),
                    )
                ).all()
            )
            auto_enabled_count = sum(1 for p in active_projects if p.id not in disabled_ids)
            result.append(
                ServiceOrganizationItem(
                    organization_id=org.id,
                    name=org.name,
                    slug=org.slug,
                    active_project_count=len(active_projects),
                    automations_enabled_project_count=auto_enabled_count,
                    created_at=org.created_at,
                )
            )
        return result

    def list_projects(
        self,
        organization_id: UUID,
        *,
        status_filter: str | None = None,
        include_completed: bool = False,
        limit: int = 100,
    ) -> list[ServiceProjectItem]:
        self._ensure_org_exists(organization_id)
        stmt = select(Project).where(Project.organization_id == organization_id)
        if status_filter:
            stmt = stmt.where(Project.status == status_filter.strip().upper())
        elif not include_completed:
            stmt = stmt.where(Project.status.notin_(["COMPLETED", "CANCELLED"]))
        projects = list(
            self.db.scalars(stmt.order_by(Project.created_at.asc()).limit(limit)).all()
        )
        settings_map = {
            s.project_id: s
            for s in self.db.scalars(
                select(ProjectAutomationSettings).where(
                    ProjectAutomationSettings.organization_id == organization_id
                )
            ).all()
        }
        items: list[ServiceProjectItem] = []
        for p in projects:
            ps = settings_map.get(p.id)
            items.append(
                ServiceProjectItem(
                    project_id=p.id,
                    organization_id=p.organization_id,
                    name=p.name,
                    description=p.description,
                    status=p.status,
                    priority=p.priority,
                    start_date=p.start_date,
                    target_date=p.target_date,
                    automations_enabled=ps.automations_enabled if ps else True,
                    deadline_monitoring_enabled=(
                        ps.deadline_monitoring_enabled if ps else True
                    ),
                    risk_escalation_enabled=ps.risk_escalation_enabled if ps else True,
                    reporting_enabled=ps.reporting_enabled if ps else True,
                    created_at=p.created_at,
                    updated_at=p.updated_at,
                )
            )
        return items

    def claim_retry_queue_events(
        self, payload: RetryQueueClaimRequest, *, worker_id: str
    ) -> list[RetryQueueClaimItem]:
        """Atomically claim retry-eligible events and create STARTED attempt rows with attempt_id."""
        now = utcnow()
        lease_until = now + timedelta(seconds=payload.lease_seconds)
        stmt = select(AutomationEvent).where(
            or_(
                and_(
                    AutomationEvent.status == "RETRYING",
                    or_(
                        AutomationEvent.next_retry_at.is_(None),
                        AutomationEvent.next_retry_at <= now,
                    ),
                ),
                and_(
                    AutomationEvent.status == "RESERVED",
                    AutomationEvent.lease_expires_at.is_not(None),
                    AutomationEvent.lease_expires_at < now,
                ),
            ),
            AutomationEvent.retry_count < AutomationEvent.max_attempts,
        )
        if payload.organization_id is not None:
            stmt = stmt.where(AutomationEvent.organization_id == payload.organization_id)
        if payload.event_types:
            norm_types = [t.strip().upper() for t in payload.event_types if t.strip()]
            if norm_types:
                stmt = stmt.where(AutomationEvent.event_type.in_(norm_types))

        candidates = list(
            self.db.scalars(
                stmt.order_by(AutomationEvent.next_retry_at.asc(), AutomationEvent.created_at.asc())
                .limit(payload.limit)
            ).all()
        )
        locked_by = (worker_id or "n8n-retry-worker")[:160]
        claimed_items: list[RetryQueueClaimItem] = []

        for ev in candidates:
            res = self.db.execute(
                update(AutomationEvent)
                .where(
                    AutomationEvent.id == ev.id,
                    AutomationEvent.organization_id == ev.organization_id,
                    or_(
                        and_(
                            AutomationEvent.status == "RETRYING",
                            or_(
                                AutomationEvent.next_retry_at.is_(None),
                                AutomationEvent.next_retry_at <= now,
                            ),
                        ),
                        and_(
                            AutomationEvent.status == "RESERVED",
                            AutomationEvent.lease_expires_at.is_not(None),
                            AutomationEvent.lease_expires_at < now,
                        ),
                    ),
                    AutomationEvent.retry_count < AutomationEvent.max_attempts,
                )
                .values(
                    status="RESERVED",
                    locked_by=locked_by,
                    locked_at=now,
                    lease_expires_at=lease_until,
                    updated_at=now,
                ),
                execution_options={"synchronize_session": False},
            )
            if res.rowcount != 1:
                continue
            self.db.refresh(ev)
            max_attempt_logged = int(
                self.db.scalar(
                    select(func.max(AutomationRetryAttempt.attempt_number)).where(
                        AutomationRetryAttempt.automation_event_id == ev.id
                    )
                )
                or 0
            )
            attempt = AutomationRetryAttempt(
                organization_id=ev.organization_id,
                automation_event_id=ev.id,
                attempt_number=max(max_attempt_logged + 1, ev.retry_count + 1),
                status="STARTED",
                workflow_name=payload.workflow_name or ev.source_workflow,
                execution_id=payload.execution_id,
                started_at=now,
            )
            self.db.add(attempt)
            self.db.flush()
            claimed_items.append(
                RetryQueueClaimItem(
                    attempt_id=attempt.id,
                    attempt_number=attempt.attempt_number,
                    event_id=ev.id,
                    organization_id=ev.organization_id,
                    project_id=ev.project_id,
                    event_type=ev.event_type,
                    entity_type=ev.entity_type,
                    entity_id=ev.entity_id,
                    idempotency_key=ev.idempotency_key,
                    payload=ev.payload,
                    status=ev.status,
                    retry_count=ev.retry_count,
                    max_attempts=ev.max_attempts,
                    locked_by=ev.locked_by,
                    lease_expires_at=ev.lease_expires_at,
                    last_error_code=ev.last_error_code,
                    last_error=ev.last_error,
                )
            )
        self.db.commit()
        return claimed_items

    def dispatch_retry_event(
        self, event_id: UUID, payload: RetryDispatchRequest
    ) -> RetryDispatchResponse:
        """Re-dispatch an eligible event through its matching webhook or internal business handler."""
        from app.models.automation import AutomationConfig
        from app.services.automation_service import AutomationService

        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == payload.organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        if ev.status in {"DELIVERED", "DEAD_LETTER", "SKIPPED"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot dispatch event in terminal status '{ev.status}'.",
            )

        now = utcnow()
        attempt: AutomationRetryAttempt | None = None
        if payload.attempt_id is not None:
            attempt = self.db.scalar(
                select(AutomationRetryAttempt).where(
                    AutomationRetryAttempt.id == payload.attempt_id,
                    AutomationRetryAttempt.automation_event_id == ev.id,
                    AutomationRetryAttempt.organization_id == payload.organization_id,
                )
            )
            if attempt is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Retry attempt not found for this event and organization.",
                )
        else:
            max_attempt_logged = int(
                self.db.scalar(
                    select(func.max(AutomationRetryAttempt.attempt_number)).where(
                        AutomationRetryAttempt.automation_event_id == ev.id
                    )
                )
                or 0
            )
            attempt = AutomationRetryAttempt(
                organization_id=ev.organization_id,
                automation_event_id=ev.id,
                attempt_number=max(max_attempt_logged + 1, ev.retry_count + 1),
                status="STARTED",
                workflow_name=payload.workflow_name or ev.source_workflow,
                execution_id=payload.execution_id,
                started_at=now,
            )
            self.db.add(attempt)
            self.db.flush()

        # Respect project automations_enabled toggle
        if ev.project_id is not None:
            ps = self._get_project_settings_row(ev.organization_id, ev.project_id)
            if ps is not None and not ps.automations_enabled:
                ev.status = "SKIPPED"
                ev.locked_by = None
                ev.lease_expires_at = None
                attempt.status = "SKIPPED"
                attempt.completed_at = now
                self.db.commit()
                return RetryDispatchResponse(
                    event_id=ev.id,
                    attempt_id=attempt.id,
                    attempt_number=attempt.attempt_number,
                    event_type=ev.event_type,
                    handler="project_disabled",
                    status=ev.status,
                    retry_count=ev.retry_count,
                    max_attempts=ev.max_attempts,
                )

        # Match enabled outbound AutomationConfig webhooks
        matching_configs = [
            c
            for c in self.db.scalars(
                select(AutomationConfig).where(
                    AutomationConfig.organization_id == ev.organization_id,
                    AutomationConfig.enabled.is_(True),
                    AutomationConfig.trigger_event_type.in_([ev.event_type, "*"]),
                )
            ).all()
            if c.project_id is None or c.project_id == ev.project_id
        ]

        handler_name = "outbound_webhook"
        backoff_seconds: int | None = None
        next_retry_at = None
        dead_lettered = False
        err_msg: str | None = None

        if matching_configs:
            auto = AutomationService(self.db, self.settings)
            prev_retry_count = ev.retry_count
            auto._deliver_event_to_matching_configs(ev)
            ev.locked_by = None
            ev.lease_expires_at = None
            if ev.status == "DELIVERED":
                attempt.status = "SUCCEEDED"
                attempt.error_message = None
            elif ev.status == "DEAD_LETTER":
                attempt.status = "DEAD_LETTERED"
                attempt.error_message = ev.last_error
                dead_lettered = True
                err_msg = ev.last_error
            else:
                attempt.status = "FAILED"
                attempt.error_message = ev.last_error
                err_msg = ev.last_error
                next_retry_at = ev.next_retry_at
                backoff_seconds = self._calculate_backoff_seconds(
                    max(ev.retry_count, prev_retry_count + 1)
                )
                attempt.backoff_seconds = backoff_seconds
                attempt.next_retry_at = next_retry_at
        elif ev.event_type == "DEADLINE_APPROACHING" and ev.project_id is not None:
            handler_name = "internal_deadline_check"
            ev.status = "DELIVERED"
            ev.completed_at = now
            ev.locked_by = None
            ev.lease_expires_at = None
            ev.last_error = None
            attempt.status = "SUCCEEDED"
        else:
            handler_name = "no_matching_webhook"
            ev.status = "SKIPPED"
            ev.locked_by = None
            ev.lease_expires_at = None
            attempt.status = "SKIPPED"

        attempt.workflow_name = payload.workflow_name or attempt.workflow_name or ev.source_workflow
        attempt.execution_id = payload.execution_id or attempt.execution_id
        attempt.completed_at = utcnow()
        self.audit.record_event(
            action="automation.retry_dispatched",
            entity_type="automation_event",
            entity_id=ev.id,
            organization_id=ev.organization_id,
            project_id=ev.project_id,
            actor_type="AUTOMATION",
            metadata={
                "handler": handler_name,
                "status": ev.status,
                "attempt_id": str(attempt.id),
                "attempt_number": attempt.attempt_number,
            },
        )
        self.db.commit()
        self.db.refresh(ev)
        return RetryDispatchResponse(
            event_id=ev.id,
            attempt_id=attempt.id,
            attempt_number=attempt.attempt_number,
            event_type=ev.event_type,
            handler=handler_name,
            status=ev.status,
            retry_count=ev.retry_count,
            max_attempts=ev.max_attempts,
            backoff_seconds=backoff_seconds,
            next_retry_at=next_retry_at,
            dead_lettered=dead_lettered,
            error_message=err_msg,
        )

    def list_project_stakeholders(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        event_type: str = "REPORT_GENERATED",
        channel: str = "EMAIL",
        severity: str = "INFO",
        roles: list[str] | None = None,
    ) -> list[ProjectStakeholderItem]:
        self._require_project_in_org(project_id, organization_id)
        stmt = (
            select(OrganizationMember, User)
            .join(User, User.id == OrganizationMember.user_id)
            .where(OrganizationMember.organization_id == organization_id)
        )
        if roles:
            norm_roles = [r.strip().upper() for r in roles if r.strip()]
            if norm_roles:
                stmt = stmt.where(OrganizationMember.role.in_(norm_roles))
        rows = self.db.execute(stmt.order_by(OrganizationMember.created_at.asc())).all()
        items: list[ProjectStakeholderItem] = []
        for member, user in rows:
            pref = self.db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.organization_id == organization_id,
                    NotificationPreference.user_id == user.id,
                )
            )
            allowed, reason = self._is_channel_allowed(
                pref,
                channel=channel,
                event_type=event_type,
                severity=severity,
            )
            items.append(
                ProjectStakeholderItem(
                    user_id=user.id,
                    email=user.email,
                    full_name=user.full_name,
                    role=member.role,
                    in_app_enabled=pref.in_app_enabled if pref else True,
                    email_enabled=pref.email_enabled if pref else True,
                    slack_enabled=pref.slack_enabled if pref else True,
                    digest_enabled=pref.digest_enabled if pref else False,
                    min_severity=pref.min_severity if pref else "INFO",
                    muted_event_types=list((pref.muted_event_types or []) if pref else []),
                    authorized_for_channel=allowed,
                    skip_reason=None if allowed else reason,
                )
            )
        return items

    def notify_report_stakeholders(
        self,
        project_id: UUID,
        report_id: UUID,
        payload: ReportNotifyRequest,
    ) -> ReportNotifyResponse:
        """Atomically create idempotent report notifications & channel reservations for authorized stakeholders."""
        project = self._require_project_in_org(project_id, payload.organization_id)
        report = self.db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.id == report_id,
                GeneratedReport.organization_id == payload.organization_id,
                GeneratedReport.project_id == project_id,
            )
        )
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report not found for this project and organization.",
            )

        valid_channels = [
            c.strip().upper()
            for c in payload.channels
            if c.strip().upper() in {"IN_APP", "EMAIL", "SLACK", "WEBHOOK"}
        ]
        if not valid_channels:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one valid channel (IN_APP, EMAIL, SLACK, WEBHOOK) is required.",
            )

        stmt = (
            select(OrganizationMember, User)
            .join(User, User.id == OrganizationMember.user_id)
            .where(OrganizationMember.organization_id == payload.organization_id)
        )
        if payload.roles:
            norm_roles = [r.strip().upper() for r in payload.roles if r.strip()]
            if norm_roles:
                stmt = stmt.where(OrganizationMember.role.in_(norm_roles))
        stakeholders = self.db.execute(stmt).all()

        msg = sanitize_error_message(
            payload.message
            or f"Report '{report.title}' for project '{project.name}' is ready for review.",
            max_length=2000,
        ) or f"Report '{report.title}' is ready."

        in_app_created = 0
        deliveries_reserved = 0
        duplicates = 0
        skipped = 0
        results: list[ReportNotifyRecipientResult] = []
        authorized_users: set[UUID] = set()

        for member, user in stakeholders:
            pref = self.db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.organization_id == payload.organization_id,
                    NotificationPreference.user_id == user.id,
                )
            )
            for ch in valid_channels:
                allowed, deny_reason = self._is_channel_allowed(
                    pref,
                    channel=ch,
                    event_type="REPORT_GENERATED",
                    severity=payload.severity,
                )
                if not allowed:
                    skipped += 1
                    results.append(
                        ReportNotifyRecipientResult(
                            user_id=user.id,
                            email=user.email,
                            full_name=user.full_name,
                            role=member.role,
                            channel=ch,
                            action="SKIPPED",
                            reason=deny_reason,
                        )
                    )
                    continue

                authorized_users.add(user.id)
                if ch == "IN_APP":
                    dedup_key = f"report_ready:{report.id}:{user.id}"
                    res = self.create_in_app_notification(
                        ServiceNotificationCreateRequest(
                            organization_id=payload.organization_id,
                            project_id=project_id,
                            user_id=user.id,
                            event_type="REPORT_GENERATED",
                            title=f"Report Ready: {report.title}"[:255],
                            message=msg,
                            severity=payload.severity,
                            entity_type="generated_report",
                            entity_id=report.id,
                            dedup_key=dedup_key,
                            source_workflow=payload.source_workflow,
                        )
                    )
                    if res.created:
                        in_app_created += 1
                        action = "NOTIFIED"
                    elif res.duplicate:
                        duplicates += 1
                        action = "DUPLICATE"
                    else:
                        skipped += 1
                        action = "SKIPPED"
                    results.append(
                        ReportNotifyRecipientResult(
                            user_id=user.id,
                            email=user.email,
                            full_name=user.full_name,
                            role=member.role,
                            channel=ch,
                            action=action,
                            reason=res.skipped_reason,
                            notification_id=res.notification_id,
                        )
                    )
                else:
                    idem_key = f"report_ready:{report.id}:{user.id}:{ch}"
                    res_d = self.reserve_notification_delivery(
                        NotificationDeliveryReserveRequest(
                            organization_id=payload.organization_id,
                            project_id=project_id,
                            user_id=user.id,
                            channel=ch,
                            event_type="REPORT_GENERATED",
                            severity=payload.severity,
                            idempotency_key=idem_key,
                            source_workflow=payload.source_workflow,
                            metadata={"report_id": str(report.id), "report_title": report.title},
                        )
                    )
                    if res_d.reserved:
                        deliveries_reserved += 1
                        action = "RESERVED"
                    elif res_d.duplicate:
                        duplicates += 1
                        action = "DUPLICATE"
                    else:
                        skipped += 1
                        action = "SKIPPED"
                    results.append(
                        ReportNotifyRecipientResult(
                            user_id=user.id,
                            email=user.email,
                            full_name=user.full_name,
                            role=member.role,
                            channel=ch,
                            action=action,
                            reason=res_d.reason if action != "RESERVED" else None,
                            delivery_id=res_d.delivery_id,
                        )
                    )

        return ReportNotifyResponse(
            report_id=report.id,
            project_id=project_id,
            organization_id=payload.organization_id,
            report_title=report.title,
            total_authorized=len(authorized_users),
            in_app_created=in_app_created,
            deliveries_reserved=deliveries_reserved,
            duplicates=duplicates,
            skipped=skipped,
            results=results,
        )
