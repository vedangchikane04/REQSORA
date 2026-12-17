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
from app.models.project import ProjectPriority, ProjectStatus
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    ctx: OrganizationContext = Depends(require_active_org_permission("project:create")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).create_project(ctx.organization.id, ctx.user, payload)


@router.get("", response_model=PaginatedResponse[ProjectResponse])
def list_projects(
    search: str | None = Query(default=None, max_length=120),
    status_filter: ProjectStatus | None = Query(default=None, alias="status"),
    priority: ProjectPriority | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: OrganizationContext = Depends(require_active_org_permission("project:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProjectResponse]:
    return ProjectService(db).list_projects(
        ctx.organization.id,
        search=search,
        status_filter=status_filter.value if status_filter else None,
        priority_filter=priority.value if priority else None,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("project:read")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).get_project(ctx.project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    ctx: ProjectContext = Depends(require_project_permission("project:update")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).update_project(ctx.project, ctx.user, payload)


@router.delete("/{project_id}", response_model=MessageResponse)
def delete_project(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("project:delete")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ProjectService(db).delete_project(ctx.project, ctx.user)
    return MessageResponse(message="Project deleted successfully.")
