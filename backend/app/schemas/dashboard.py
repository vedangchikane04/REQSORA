from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.audit import AuditLogResponse
from app.schemas.integrations import IntegrationHealthItem


class DashboardMetrics(BaseModel):
    total_projects: int
    active_projects: int
    at_risk_projects: int = 0
    total_requirements: int
    open_delivery_risks: int | None
    risk_intelligence_enabled: bool
    open_scope_drift_findings: int = 0
    requirements_awaiting_verification: int
    requirements_without_evidence: int = 0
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
    integration_health: list[IntegrationHealthItem] = []
    projects: list[DashboardProjectSummary]
    recent_activities: list[AuditLogResponse]


class ProjectDashboardResponse(BaseModel):
    project_id: UUID
    project_name: str
    project_status: str
    target_date: date | None
    health_score: float | None
    health_status: str
    requirement_count: int
    verified_requirement_count: int
    requirement_coverage_pct: float
    evidence_completeness_pct: float
    scope_drift_count: int
    open_risks_count: int
    blockers_count: int
    pending_approvals_count: int
    pull_requests_count: int
    commits_count: int
    jira_issues_count: int
    slack_messages_count: int
    documents_count: int
    risk_history: list[dict]
    upcoming_milestones: list[dict]
    recent_activities: list[AuditLogResponse]
