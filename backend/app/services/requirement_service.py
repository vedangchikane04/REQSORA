import math

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.intelligence import Approval
from app.models.mixins import utcnow
from app.models.project import Project
from app.models.requirement import ProjectRequirement, RequirementApprovalStatus
from app.models.user import User
from app.repositories.requirement_repository import RequirementRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requirement import (
    RequirementApprovalDecisionRequest,
    RequirementCreate,
    RequirementResponse,
    RequirementUpdate,
)
from app.services.audit_service import AuditService


class RequirementService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RequirementRepository(db)
        self.audit_service = AuditService(db)

    def create_requirement(
        self,
        project: Project,
        actor: User,
        payload: RequirementCreate,
    ) -> RequirementResponse:
        code = payload.requirement_code.strip()
        if self.repo.get_by_code(project.id, code) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Requirement code '{code}' already exists in this project.",
            )

        requirement = ProjectRequirement(
            project_id=project.id,
            organization_id=project.organization_id,
            requirement_code=code,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            category=payload.category.strip() if payload.category else None,
            priority=payload.priority.value,
            acceptance_criteria=(
                payload.acceptance_criteria.strip() if payload.acceptance_criteria else None
            ),
            current_status=payload.current_status.value,
            confidence_score=payload.confidence_score,
        )
        self.repo.create(requirement)
        self.audit_service.record_event(
            organization_id=project.organization_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=actor.id,
            action="REQUIREMENT_CREATED",
            entity_type="REQUIREMENT",
            entity_id=requirement.id,
            metadata={
                "requirement_code": requirement.requirement_code,
                "title": requirement.title,
            },
        )
        self.db.commit()
        self.db.refresh(requirement)
        return RequirementResponse.model_validate(requirement)

    def list_requirements(
        self,
        project: Project,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        priority_filter: str | None = None,
        category_filter: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[RequirementResponse]:
        items, total = self.repo.list_paginated(
            project.id,
            project.organization_id,
            search=search,
            status=status_filter,
            priority=priority_filter,
            category=category_filter,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=[RequirementResponse.model_validate(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def update_requirement(
        self,
        requirement: ProjectRequirement,
        actor: User,
        payload: RequirementUpdate,
    ) -> RequirementResponse:
        data = payload.model_dump(exclude_unset=True)
        if "requirement_code" in data and data["requirement_code"] is not None:
            new_code = data["requirement_code"].strip()
            if new_code != requirement.requirement_code:
                existing = self.repo.get_by_code(requirement.project_id, new_code)
                if existing is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Requirement code '{new_code}' already exists in this project.",
                    )
            data["requirement_code"] = new_code

        updated_fields: list[str] = []
        for field, value in data.items():
            if field in {"priority", "current_status"} and value is not None:
                value = value.value
            elif isinstance(value, str):
                value = value.strip()
            if getattr(requirement, field) != value:
                setattr(requirement, field, value)
                updated_fields.append(field)

        if updated_fields:
            self.audit_service.record_event(
                organization_id=requirement.organization_id,
                project_id=requirement.project_id,
                actor_type="USER",
                actor_id=actor.id,
                action="REQUIREMENT_UPDATED",
                entity_type="REQUIREMENT",
                entity_id=requirement.id,
                metadata={
                    "requirement_code": requirement.requirement_code,
                    "updated_fields": updated_fields,
                },
            )

        self.db.commit()
        self.db.refresh(requirement)
        return RequirementResponse.model_validate(requirement)

    def delete_requirement(
        self,
        requirement: ProjectRequirement,
        actor: User,
    ) -> None:
        org_id = requirement.organization_id
        proj_id = requirement.project_id
        req_id = requirement.id
        req_code = requirement.requirement_code
        req_title = requirement.title

        self.repo.delete(requirement)
        self.audit_service.record_event(
            organization_id=org_id,
            project_id=proj_id,
            actor_type="USER",
            actor_id=actor.id,
            action="REQUIREMENT_DELETED",
            entity_type="REQUIREMENT",
            entity_id=req_id,
            metadata={"requirement_code": req_code, "title": req_title},
        )
        self.db.commit()

    def decide_approval(
        self,
        requirement: ProjectRequirement,
        actor: User,
        *,
        approve: bool,
        payload: RequirementApprovalDecisionRequest | None = None,
    ) -> RequirementResponse:
        now = utcnow()
        new_status = (
            RequirementApprovalStatus.APPROVED.value
            if approve
            else RequirementApprovalStatus.REJECTED.value
        )
        requirement.approval_status = new_status
        requirement.approved_by = actor.id
        requirement.approved_at = now

        approval = Approval(
            organization_id=requirement.organization_id,
            project_id=requirement.project_id,
            requirement_id=requirement.id,
            approval_type="REQUIREMENT",
            title=f"Requirement {requirement.requirement_code}: {requirement.title}",
            requested_by=actor.id,
            approver_id=actor.id,
            status=new_status,
            decision_notes=payload.decision_notes if payload else None,
            decided_at=now,
        )
        self.db.add(approval)
        self.audit_service.record_event(
            organization_id=requirement.organization_id,
            project_id=requirement.project_id,
            actor_type="USER",
            actor_id=actor.id,
            action="REQUIREMENT_APPROVED" if approve else "REQUIREMENT_REJECTED",
            entity_type="REQUIREMENT",
            entity_id=requirement.id,
            metadata={
                "requirement_code": requirement.requirement_code,
                "approval_status": new_status,
                "decision_notes": payload.decision_notes if payload else None,
            },
        )
        self.db.commit()
        self.db.refresh(requirement)
        return RequirementResponse.model_validate(requirement)
