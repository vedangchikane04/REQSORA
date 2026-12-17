from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.intelligence import Approval, RiskDetection
from app.models.organization import Organization
from app.models.project import Project, ProjectStatus
from app.models.requirement import ProjectRequirement, RequirementStatus
from app.repositories.project_repository import ProjectRepository
from app.schemas.dashboard import (
    DashboardMetrics,
    DashboardOverviewResponse,
    DashboardProjectSummary,
    StatusBreakdownItem,
)
from app.services.audit_service import AuditService


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.project_repo = ProjectRepository(db)
        self.audit_service = AuditService(db)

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

        # Risk intelligence engine belongs to Phase 2+: expose real DB counts if present,
        # and flag risk_intelligence_enabled=False so UI clearly distinguishes unavailable data.
        risk_count = int(
            self.db.scalar(
                select(func.count(RiskDetection.id)).where(
                    RiskDetection.organization_id == org_id,
                    RiskDetection.status == "OPEN",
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
                total_requirements=total_requirements,
                open_delivery_risks=risk_count if risk_count > 0 else None,
                risk_intelligence_enabled=False,
                requirements_awaiting_verification=requirements_awaiting_verification,
                pending_approvals=pending_approvals,
            ),
            project_status_breakdown=project_status_breakdown,
            requirement_status_breakdown=requirement_status_breakdown,
            projects=project_summaries,
            recent_activities=activities_page.items,
        )
