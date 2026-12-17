from datetime import date
from uuid import UUID

from pydantic import BaseModel

from app.schemas.audit import AuditLogResponse


class DashboardMetrics(BaseModel):
    total_projects: int
    active_projects: int
    total_requirements: int
    open_delivery_risks: int | None
    risk_intelligence_enabled: bool
    requirements_awaiting_verification: int
    pending_approvals: int


class DashboardProjectSummary(BaseModel):
    id: UUID
    name: str
    status: str
    priority: str
    target_date: date | None
    requirement_count: int
    verified_requirement_count: int
    progress_percentage: float


class StatusBreakdownItem(BaseModel):
    status: str
    count: int


class DashboardOverviewResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    metrics: DashboardMetrics
    project_status_breakdown: list[StatusBreakdownItem]
    requirement_status_breakdown: list[StatusBreakdownItem]
    projects: list[DashboardProjectSummary]
    recent_activities: list[AuditLogResponse]
