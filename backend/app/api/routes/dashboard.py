from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_active_org_permission,
    require_project_permission,
)
from app.core.database import get_db
from app.schemas.dashboard import DashboardOverviewResponse, ProjectDashboardResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    ctx: OrganizationContext = Depends(require_active_org_permission("project:read")),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    return DashboardService(db).get_overview(ctx.organization)


@router.get("/projects/{project_id}/dashboard", response_model=ProjectDashboardResponse)
def get_project_dashboard(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("project:read")),
    db: Session = Depends(get_db),
) -> ProjectDashboardResponse:
    return DashboardService(db).get_project_dashboard(ctx.project)
