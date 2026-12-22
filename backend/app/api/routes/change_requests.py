from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_active_org_permission,
    require_project_permission,
)
from app.core.database import get_db
from app.schemas.governance import (
    ApprovalDecisionRequest,
    ApprovalResponse,
    ChangeRequestCreate,
    ChangeRequestDecisionRequest,
    ChangeRequestResponse,
    ChangeRequestUpdate,
)
from app.services.change_request_service import ChangeRequestService

router = APIRouter(tags=["Change Requests & Approvals"])


@router.get("/change-requests", response_model=list[ChangeRequestResponse])
def list_org_change_requests(
    project_id: UUID | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("change_request:read")),
    db: Session = Depends(get_db),
) -> list[ChangeRequestResponse]:
    return ChangeRequestService(db).list_change_requests(
        ctx.organization.id, project_id=project_id
    )


@router.post(
    "/projects/{project_id}/change-requests",
    response_model=ChangeRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_change_request(
    project_id: UUID,
    payload: ChangeRequestCreate,
    ctx: ProjectContext = Depends(require_project_permission("change_request:create")),
    db: Session = Depends(get_db),
) -> ChangeRequestResponse:
    return ChangeRequestService(db).create_change_request(ctx.project, ctx.user, payload)


@router.patch("/change-requests/{cr_id}", response_model=ChangeRequestResponse)
def update_change_request(
    cr_id: UUID,
    payload: ChangeRequestUpdate,
    ctx: OrganizationContext = Depends(require_active_org_permission("change_request:update")),
    db: Session = Depends(get_db),
) -> ChangeRequestResponse:
    return ChangeRequestService(db).update_change_request(
        ctx.organization.id, cr_id, ctx.user, payload
    )


@router.post(
    "/change-requests/{cr_id}/ai-impact",
    response_model=ChangeRequestResponse,
)
def analyze_change_request_impact(
    cr_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> ChangeRequestResponse:
    return ChangeRequestService(db).run_ai_impact_analysis(
        ctx.organization.id, cr_id, ctx.user
    )


@router.post(
    "/change-requests/{cr_id}/decide",
    response_model=ChangeRequestResponse,
)
def decide_change_request(
    cr_id: UUID,
    payload: ChangeRequestDecisionRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("change_request:decide")),
    db: Session = Depends(get_db),
) -> ChangeRequestResponse:
    return ChangeRequestService(db).decide_change_request(
        ctx.organization.id, cr_id, ctx.user, payload
    )


@router.get("/approvals", response_model=list[ApprovalResponse])
def list_org_approvals(
    project_id: UUID | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("approval:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalResponse]:
    return ChangeRequestService(db).list_approvals(ctx.organization.id, project_id=project_id)


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalResponse)
def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("approval:decide")),
    db: Session = Depends(get_db),
) -> ApprovalResponse:
    return ChangeRequestService(db).decide_approval(
        ctx.organization.id, approval_id, ctx.user, payload
    )
