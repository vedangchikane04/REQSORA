from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    ProjectContext,
    RequirementContext,
    require_project_permission,
    require_requirement_permission,
)
from app.core.database import get_db
from app.models.project import ProjectPriority
from app.models.requirement import RequirementStatus
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.requirement import (
    RequirementApprovalDecisionRequest,
    RequirementCreate,
    RequirementResponse,
    RequirementUpdate,
)
from app.services.requirement_service import RequirementService

router = APIRouter(tags=["Requirements"])


@router.post(
    "/projects/{project_id}/requirements",
    response_model=RequirementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_requirement(
    project_id: UUID,
    payload: RequirementCreate,
    ctx: ProjectContext = Depends(require_project_permission("requirement:create")),
    db: Session = Depends(get_db),
) -> RequirementResponse:
    return RequirementService(db).create_requirement(ctx.project, ctx.user, payload)


@router.get(
    "/projects/{project_id}/requirements",
    response_model=PaginatedResponse[RequirementResponse],
)
def list_requirements(
    project_id: UUID,
    search: str | None = Query(default=None, max_length=120),
    status_filter: RequirementStatus | None = Query(default=None, alias="status"),
    priority: ProjectPriority | None = Query(default=None),
    category: str | None = Query(default=None, max_length=100),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_permission("requirement:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RequirementResponse]:
    return RequirementService(db).list_requirements(
        ctx.project,
        search=search,
        status_filter=status_filter.value if status_filter else None,
        priority_filter=priority.value if priority else None,
        category_filter=category,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/requirements/{requirement_id}", response_model=RequirementResponse)
def get_requirement(
    requirement_id: UUID,
    ctx: RequirementContext = Depends(require_requirement_permission("requirement:read")),
) -> RequirementResponse:
    return RequirementResponse.model_validate(ctx.requirement)


@router.patch("/requirements/{requirement_id}", response_model=RequirementResponse)
def update_requirement(
    requirement_id: UUID,
    payload: RequirementUpdate,
    ctx: RequirementContext = Depends(require_requirement_permission("requirement:update")),
    db: Session = Depends(get_db),
) -> RequirementResponse:
    return RequirementService(db).update_requirement(ctx.requirement, ctx.user, payload)


@router.delete("/requirements/{requirement_id}", response_model=MessageResponse)
def delete_requirement(
    requirement_id: UUID,
    ctx: RequirementContext = Depends(require_requirement_permission("requirement:delete")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    RequirementService(db).delete_requirement(ctx.requirement, ctx.user)
    return MessageResponse(message="Requirement deleted successfully.")


@router.post("/requirements/{requirement_id}/approve", response_model=RequirementResponse)
def approve_requirement(
    requirement_id: UUID,
    payload: RequirementApprovalDecisionRequest | None = None,
    ctx: RequirementContext = Depends(require_requirement_permission("requirement:approve")),
    db: Session = Depends(get_db),
) -> RequirementResponse:
    return RequirementService(db).decide_approval(
        ctx.requirement, ctx.user, approve=True, payload=payload
    )


@router.post("/requirements/{requirement_id}/reject", response_model=RequirementResponse)
def reject_requirement(
    requirement_id: UUID,
    payload: RequirementApprovalDecisionRequest | None = None,
    ctx: RequirementContext = Depends(require_requirement_permission("requirement:approve")),
    db: Session = Depends(get_db),
) -> RequirementResponse:
    return RequirementService(db).decide_approval(
        ctx.requirement, ctx.user, approve=False, payload=payload
    )
