from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_org_permission,
    require_project_permission,
)
from app.core.database import get_db
from app.schemas.audit import AuditLogResponse
from app.schemas.common import PaginatedResponse
from app.services.audit_service import AuditService

router = APIRouter(tags=["Activities & Audit Logs"])


@router.get(
    "/organizations/{organization_id}/activities",
    response_model=PaginatedResponse[AuditLogResponse],
)
def list_organization_activities(
    organization_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: OrganizationContext = Depends(require_org_permission("audit:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogResponse]:
    return AuditService(db).list_organization_activities(
        organization_id, page=page, page_size=page_size
    )


@router.get(
    "/projects/{project_id}/activities",
    response_model=PaginatedResponse[AuditLogResponse],
)
def list_project_activities(
    project_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_permission("audit:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogResponse]:
    return AuditService(db).list_project_activities(
        ctx.project.organization_id, project_id, page=page, page_size=page_size
    )
