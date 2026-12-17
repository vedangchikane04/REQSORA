from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import OrganizationContext, require_active_org_permission
from app.core.database import get_db
from app.schemas.dashboard import DashboardOverviewResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    ctx: OrganizationContext = Depends(require_active_org_permission("project:read")),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    return DashboardService(db).get_overview(ctx.organization)
