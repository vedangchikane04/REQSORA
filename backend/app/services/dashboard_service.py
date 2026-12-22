from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai_governance import ChangeRequest, RiskHistory
from app.models.documents import Document, DriveFolderMapping, GoogleDriveConnection
from app.models.github import GitHubInstallation, ProjectRepositoryMapping
from app.models.intelligence import (
    Approval,
    DevelopmentEvent,
    PullRequest,
    RequirementEvidence,
    RiskDetection,
    ScopeChange,
)
from app.models.jira import JiraConnection, JiraIssue, JiraProjectMapping
from app.models.organization import Organization
from app.models.project import Project, ProjectStatus
from app.models.requirement import ProjectRequirement, RequirementStatus
from app.models.slack import SlackChannelMapping, SlackMessage, SlackWorkspace
from app.repositories.project_repository import ProjectRepository
from app.schemas.dashboard import (
    DashboardMetrics,
    DashboardOverviewResponse,
    DashboardProjectSummary,
    ProjectDashboardResponse,
    StatusBreakdownItem,
)
from app.schemas.integrations import IntegrationHealthItem
from app.services.audit_service import AuditService


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.project_repo = ProjectRepository(db)
        self.audit_service = AuditService(db)

    def _get_integration_health(self, org_id: UUID) -> list[IntegrationHealthItem]:
        gh_inst = self.db.scalar(
            select(GitHubInstallation).where(GitHubInstallation.organization_id == org_id)
        )
        gh_mapped = int(
            self.db.scalar(
                select(func.count(ProjectRepositoryMapping.id)).where(
                    ProjectRepositoryMapping.organization_id == org_id
                )
            )
            or 0
        )

        jira_conn = self.db.scalar(
            select(JiraConnection).where(JiraConnection.organization_id == org_id)
        )
        jira_mapped = int(
            self.db.scalar(
                select(func.count(JiraProjectMapping.id)).where(
                    JiraProjectMapping.organization_id == org_id
                )
            )
            or 0
        )

        slack_ws = self.db.scalar(
            select(SlackWorkspace).where(SlackWorkspace.organization_id == org_id)
        )
        slack_mapped = int(
            self.db.scalar(
                select(func.count(SlackChannelMapping.id)).where(
                    SlackChannelMapping.organization_id == org_id
                )
            )
            or 0
        )

        drive_conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == org_id
            )
        )
        drive_mapped = int(
            self.db.scalar(
                select(func.count(DriveFolderMapping.id)).where(
                    DriveFolderMapping.organization_id == org_id
                )
            )
            or 0
        )

        return [
            IntegrationHealthItem(
                provider="GITHUB",
                configured=self.settings.is_github_app_configured,
                connected=bool(gh_inst and gh_inst.status == "ACTIVE"),
                status=gh_inst.status if gh_inst else "NOT_CONNECTED",
                last_synced_at=gh_inst.last_synced_at if gh_inst else None,
                last_error=gh_inst.last_error if gh_inst else None,
                mapped_count=gh_mapped,
            ),
            IntegrationHealthItem(
                provider="JIRA",
                configured=self.settings.is_jira_configured,
                connected=bool(jira_conn and jira_conn.status == "ACTIVE"),
                status=jira_conn.status if jira_conn else "NOT_CONNECTED",
                last_synced_at=jira_conn.last_synced_at if jira_conn else None,
                last_error=jira_conn.last_error if jira_conn else None,
                mapped_count=jira_mapped,
            ),
            IntegrationHealthItem(
                provider="SLACK",
                configured=self.settings.is_slack_configured,
                connected=bool(slack_ws and slack_ws.status == "ACTIVE"),
                status=slack_ws.status if slack_ws else "NOT_CONNECTED",
                last_synced_at=slack_ws.last_synced_at if slack_ws else None,
                last_error=slack_ws.last_error if slack_ws else None,
                mapped_count=slack_mapped,
            ),
            IntegrationHealthItem(
                provider="GOOGLE_DRIVE",
                configured=self.settings.is_google_drive_configured,
                connected=bool(drive_conn and drive_conn.status == "ACTIVE"),
                status=drive_conn.status if drive_conn else "NOT_CONNECTED",
                last_synced_at=drive_conn.last_synced_at if drive_conn else None,
                last_error=drive_conn.last_error if drive_conn else None,
                mapped_count=drive_mapped,
            ),
        ]

    def get_overview(self, organization: Organization) -> DashboardOverviewResponse:
        org_id: UUID = organization.id

        total_projects = int(
            self.db.scalar(
                select(func.count(Project.id)).where(Project.organization_id == org_id)
            )
            or 0
        )
        active_projects = int(
            self.db.scalar(
                select(func.count(Project.id)).where(
                    Project.organization_id == org_id,
                    Project.status == ProjectStatus.ACTIVE.value,
                )
            )
            or 0
        )
        total_requirements = int(
            self.db.scalar(
                select(func.count(ProjectRequirement.id)).where(
                    ProjectRequirement.organization_id == org_id
                )
            )
            or 0
        )
        requirements_awaiting_verification = int(
            self.db.scalar(
                select(func.count(ProjectRequirement.id)).where(
                    ProjectRequirement.organization_id == org_id,
                    ProjectRequirement.current_status.in_(
                        [
                            RequirementStatus.EVIDENCE_FOUND.value,
                            RequirementStatus.NEEDS_VERIFICATION.value,
                        ]
                    ),
                )
            )
            or 0
        )

        reqs_with_evidence = int(
            self.db.scalar(
                select(func.count(func.distinct(RequirementEvidence.requirement_id))).where(
                    RequirementEvidence.organization_id == org_id,
                    RequirementEvidence.review_status != "REJECTED",
                )
            )
            or 0
        )
        requirements_without_evidence = max(0, total_requirements - reqs_with_evidence)

        risk_count = int(
            self.db.scalar(
                select(func.count(RiskDetection.id)).where(
                    RiskDetection.organization_id == org_id,
                    RiskDetection.status.in_(["OPEN", "MITIGATING"]),
                )
            )
            or 0
        )
        at_risk_projects = int(
            self.db.scalar(
                select(func.count(func.distinct(RiskDetection.project_id))).where(
                    RiskDetection.organization_id == org_id,
                    RiskDetection.status.in_(["OPEN", "MITIGATING"]),
                    RiskDetection.severity.in_(["HIGH", "CRITICAL"]),
                )
            )
            or 0
        )
        open_scope_drift = int(
            self.db.scalar(
                select(func.count(ScopeChange.id)).where(
                    ScopeChange.organization_id == org_id,
                    ScopeChange.review_status != "DISMISSED",
                )
            )
            or 0
        )
        pending_approvals = int(
            self.db.scalar(
                select(func.count(Approval.id)).where(
                    Approval.organization_id == org_id,
                    Approval.status == "PENDING",
                )
            )
            or 0
        )

        proj_breakdown_rows = self.db.execute(
            select(Project.status, func.count(Project.id))
            .where(Project.organization_id == org_id)
            .group_by(Project.status)
        ).all()
        project_status_breakdown = [
            StatusBreakdownItem(status=status_val, count=int(cnt))
            for status_val, cnt in proj_breakdown_rows
        ]

        req_breakdown_rows = self.db.execute(
            select(ProjectRequirement.current_status, func.count(ProjectRequirement.id))
            .where(ProjectRequirement.organization_id == org_id)
            .group_by(ProjectRequirement.current_status)
        ).all()
        requirement_status_breakdown = [
            StatusBreakdownItem(status=status_val, count=int(cnt))
            for status_val, cnt in req_breakdown_rows
        ]

        recent_projects, _ = self.project_repo.list_paginated(
            org_id, sort_by="updated_at", sort_order="desc", page=1, page_size=8
        )
        counts_map = self.project_repo.get_requirement_counts([p.id for p in recent_projects])
        project_summaries: list[DashboardProjectSummary] = []
        for p in recent_projects:
            total_req, verified_req = counts_map.get(p.id, (0, 0))
            progress = round((verified_req / total_req) * 100.0, 1) if total_req > 0 else 0.0
            project_summaries.append(
                DashboardProjectSummary(
                    id=p.id,
                    name=p.name,
                    status=p.status,
                    priority=p.priority,
                    target_date=p.target_date,
                    requirement_count=total_req,
                    verified_requirement_count=verified_req,
                    progress_percentage=progress,
                )
            )

        activities_page = self.audit_service.list_organization_activities(
            org_id, page=1, page_size=12
        )

        return DashboardOverviewResponse(
            organization_id=org_id,
            organization_name=organization.name,
            metrics=DashboardMetrics(
                total_projects=total_projects,
                active_projects=active_projects,
                at_risk_projects=at_risk_projects,
                total_requirements=total_requirements,
                open_delivery_risks=risk_count,
                risk_intelligence_enabled=True,
                open_scope_drift_findings=open_scope_drift,
                requirements_awaiting_verification=requirements_awaiting_verification,
                requirements_without_evidence=requirements_without_evidence,
                pending_approvals=pending_approvals,
            ),
            project_status_breakdown=project_status_breakdown,
            requirement_status_breakdown=requirement_status_breakdown,
            integration_health=self._get_integration_health(org_id),
            projects=project_summaries,
            recent_activities=activities_page.items,
        )

    def get_project_dashboard(self, project: Project) -> ProjectDashboardResponse:
        org_id = project.organization_id
        pid = project.id

        req_count = int(
            self.db.scalar(
                select(func.count(ProjectRequirement.id)).where(
                    ProjectRequirement.project_id == pid
                )
            )
            or 0
        )
        verified_count = int(
            self.db.scalar(
                select(func.count(ProjectRequirement.id)).where(
                    ProjectRequirement.project_id == pid,
                    ProjectRequirement.current_status == RequirementStatus.VERIFIED.value,
                )
            )
            or 0
        )
        reqs_with_ev = int(
            self.db.scalar(
                select(func.count(func.distinct(RequirementEvidence.requirement_id))).where(
                    RequirementEvidence.project_id == pid,
                    RequirementEvidence.review_status != "REJECTED",
                )
            )
            or 0
        )
        scope_drift_count = int(
            self.db.scalar(
                select(func.count(ScopeChange.id)).where(
                    ScopeChange.project_id == pid,
                    ScopeChange.review_status != "DISMISSED",
                )
            )
            or 0
        )
        open_risks_count = int(
            self.db.scalar(
                select(func.count(RiskDetection.id)).where(
                    RiskDetection.project_id == pid,
                    RiskDetection.status.in_(["OPEN", "MITIGATING"]),
                )
            )
            or 0
        )
        blockers_count = int(
            self.db.scalar(
                select(func.count(RiskDetection.id)).where(
                    RiskDetection.project_id == pid,
                    RiskDetection.status.in_(["OPEN", "MITIGATING"]),
                    RiskDetection.is_blocker.is_(True),
                )
            )
            or 0
        )
        pending_approvals_count = int(
            self.db.scalar(
                select(func.count(Approval.id)).where(
                    Approval.project_id == pid, Approval.status == "PENDING"
                )
            )
            or 0
        )
        prs_count = int(
            self.db.scalar(select(func.count(PullRequest.id)).where(PullRequest.project_id == pid))
            or 0
        )
        commits_count = int(
            self.db.scalar(
                select(func.count(DevelopmentEvent.id)).where(
                    DevelopmentEvent.project_id == pid,
                    DevelopmentEvent.event_type == "COMMIT",
                )
            )
            or 0
        )
        jira_count = int(
            self.db.scalar(select(func.count(JiraIssue.id)).where(JiraIssue.project_id == pid))
            or 0
        )
        slack_count = int(
            self.db.scalar(
                select(func.count(SlackMessage.id)).where(SlackMessage.project_id == pid)
            )
            or 0
        )
        docs_count = int(
            self.db.scalar(select(func.count(Document.id)).where(Document.project_id == pid)) or 0
        )

        history_rows = list(
            self.db.scalars(
                select(RiskHistory)
                .where(RiskHistory.project_id == pid)
                .order_by(desc(RiskHistory.recorded_at))
                .limit(12)
            ).all()
        )
        latest_risk = history_rows[0] if history_rows else None
        health_score = (
            round(max(0.0, 100.0 - latest_risk.overall_risk_score), 1)
            if latest_risk
            else None
        )
        if health_score is None:
            health_status = "UNASSESSED"
        elif health_score >= 75:
            health_status = "HEALTHY"
        elif health_score >= 50:
            health_status = "AT_RISK"
        else:
            health_status = "CRITICAL"

        upcoming_milestones: list[dict] = []
        if project.target_date:
            upcoming_milestones.append(
                {
                    "title": f"{project.name} Target Delivery",
                    "due_date": project.target_date.isoformat(),
                    "status": project.status,
                }
            )

        activities = self.audit_service.list_project_activities(
            org_id, pid, page=1, page_size=10
        )

        return ProjectDashboardResponse(
            project_id=pid,
            project_name=project.name,
            project_status=project.status,
            target_date=project.target_date,
            health_score=health_score,
            health_status=health_status,
            requirement_count=req_count,
            verified_requirement_count=verified_count,
            requirement_coverage_pct=(
                round((verified_count / req_count) * 100.0, 1) if req_count > 0 else 0.0
            ),
            evidence_completeness_pct=(
                round((reqs_with_ev / req_count) * 100.0, 1) if req_count > 0 else 0.0
            ),
            scope_drift_count=scope_drift_count,
            open_risks_count=open_risks_count,
            blockers_count=blockers_count,
            pending_approvals_count=pending_approvals_count,
            pull_requests_count=prs_count,
            commits_count=commits_count,
            jira_issues_count=jira_count,
            slack_messages_count=slack_count,
            documents_count=docs_count,
            risk_history=[
                {
                    "recorded_at": h.recorded_at.isoformat(),
                    "overall_risk_score": h.overall_risk_score,
                    "risk_level": h.risk_level,
                }
                for h in reversed(history_rows)
            ],
            upcoming_milestones=upcoming_milestones,
            recent_activities=activities.items,
        )
