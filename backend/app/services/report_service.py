import io
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.ai_governance import ChangeRequest, GeneratedReport
from app.models.audit import AuditLog
from app.models.documents import Document
from app.models.intelligence import (
    Approval,
    DevelopmentEvent,
    PullRequest,
    RequirementEvidence,
    RiskDetection,
    ScopeChange,
)
from app.models.jira import JiraIssue
from app.models.mixins import utcnow
from app.models.project import Project
from app.models.requirement import ProjectRequirement
from app.schemas.governance import GeneratedReportResponse, ReportGenerateRequest
from app.services.audit_service import AuditService


class ReportService:
    """Generates database-backed delivery reports with source references and PDF export."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = AuditService(db)

    def generate_report(
        self, organization_id: UUID, user_id: UUID, payload: ReportGenerateRequest
    ) -> GeneratedReportResponse:
        project: Project | None = None
        if payload.project_id is not None:
            project = self.db.scalar(
                select(Project).where(
                    Project.id == payload.project_id,
                    Project.organization_id == organization_id,
                )
            )
            if project is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found in active organization.",
                )

        req_filter = [ProjectRequirement.organization_id == organization_id]
        ev_filter = [RequirementEvidence.organization_id == organization_id]
        drift_filter = [ScopeChange.organization_id == organization_id]
        risk_filter = [RiskDetection.organization_id == organization_id]
        app_filter = [Approval.organization_id == organization_id]
        pr_filter = [PullRequest.organization_id == organization_id]
        jira_filter = [JiraIssue.organization_id == organization_id]
        doc_filter = [Document.organization_id == organization_id]
        act_filter = [DevelopmentEvent.organization_id == organization_id]

        if project is not None:
            req_filter.append(ProjectRequirement.project_id == project.id)
            ev_filter.append(RequirementEvidence.project_id == project.id)
            drift_filter.append(ScopeChange.project_id == project.id)
            risk_filter.append(RiskDetection.project_id == project.id)
            app_filter.append(Approval.project_id == project.id)
            pr_filter.append(PullRequest.project_id == project.id)
            jira_filter.append(JiraIssue.project_id == project.id)
            doc_filter.append(Document.project_id == project.id)
            act_filter.append(DevelopmentEvent.project_id == project.id)

        reqs = list(self.db.scalars(select(ProjectRequirement).where(*req_filter)).all())
        ev_items = list(self.db.scalars(select(RequirementEvidence).where(*ev_filter)).all())
        drifts = list(self.db.scalars(select(ScopeChange).where(*drift_filter)).all())
        risks = list(self.db.scalars(select(RiskDetection).where(*risk_filter)).all())
        approvals = list(self.db.scalars(select(Approval).where(*app_filter)).all())
        pr_count = int(self.db.scalar(select(func.count(PullRequest.id)).where(*pr_filter)) or 0)
        jira_count = int(self.db.scalar(select(func.count(JiraIssue.id)).where(*jira_filter)) or 0)
        doc_count = int(self.db.scalar(select(func.count(Document.id)).where(*doc_filter)) or 0)
        dev_ev_count = int(
            self.db.scalar(select(func.count(DevelopmentEvent.id)).where(*act_filter)) or 0
        )

        reqs_with_ev = {e.requirement_id for e in ev_items if e.review_status != "REJECTED"}
        verified_reqs = [r for r in reqs if r.current_status == "VERIFIED"]
        pending_approvals = [a for a in approvals if a.status == "PENDING"]
        open_risks = [r for r in risks if r.status in {"OPEN", "MITIGATING"}]
        open_drifts = [d for d in drifts if d.review_status != "DISMISSED"]

        summary: dict[str, Any] = {
            "scope": project.name if project else "Organization-Wide",
            "report_type": payload.report_type,
            "total_requirements": len(reqs),
            "verified_requirements": len(verified_reqs),
            "requirements_with_evidence": len(reqs_with_ev),
            "requirements_without_evidence": max(0, len(reqs) - len(reqs_with_ev)),
            "evidence_coverage_pct": (
                round((len(reqs_with_ev) / len(reqs)) * 100.0, 1) if reqs else 0.0
            ),
            "open_scope_drift_findings": len(open_drifts),
            "open_risks": len(open_risks),
            "pending_approvals": len(pending_approvals),
            "pull_requests_synced": pr_count,
            "jira_issues_synced": jira_count,
            "documents_ingested": doc_count,
            "development_events_total": dev_ev_count,
        }

        refs: list[dict[str, Any]] = []
        for r in reqs[:10]:
            refs.append({"type": "requirement", "code": r.requirement_code, "title": r.title})
        for d in open_drifts[:10]:
            refs.append({"type": "scope_drift", "title": d.title, "severity": d.severity})
        for rk in open_risks[:10]:
            refs.append({"type": "risk", "title": rk.title, "severity": rk.severity})

        title = (
            payload.title.strip()
            if payload.title
            else f"{payload.report_type.replace('_', ' ').title()} — {summary['scope']}"
        )
        report = GeneratedReport(
            organization_id=organization_id,
            project_id=project.id if project else None,
            report_type=payload.report_type,
            title=title[:255],
            summary_json=summary,
            source_references=refs,
            generated_by_user_id=user_id,
            generated_at=utcnow(),
        )
        self.db.add(report)
        self.audit.record_event(
            action="report.generated",
            entity_type="generated_report",
            entity_id=report.id,
            organization_id=organization_id,
            project_id=project.id if project else None,
            actor_type="USER",
            actor_id=user_id,
            metadata={"report_type": payload.report_type, "title": title},
        )
        self.db.commit()
        self.db.refresh(report)
        return GeneratedReportResponse.model_validate(report)

    def list_reports(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[GeneratedReportResponse]:
        stmt = select(GeneratedReport).where(
            GeneratedReport.organization_id == organization_id
        )
        if project_id is not None:
            stmt = stmt.where(GeneratedReport.project_id == project_id)
        rows = list(self.db.scalars(stmt.order_by(desc(GeneratedReport.generated_at))).all())
        return [GeneratedReportResponse.model_validate(r) for r in rows]

    def render_pdf(self, organization_id: UUID, report_id: UUID) -> tuple[bytes, str]:
        report = self.db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.id == report_id,
                GeneratedReport.organization_id == organization_id,
            )
        )
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found."
            )

        buf = io.BytesIO()
        pdf = canvas.Canvas(buf, pagesize=letter)
        width, height = letter
        y = height - 54

        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(48, y, "REQSORA Governance Report")
        y -= 22
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(48, y, report.title[:90])
        y -= 18
        pdf.setFont("Helvetica", 9)
        pdf.drawString(
            48,
            y,
            f"Type: {report.report_type}   Generated At: {report.generated_at.isoformat()}",
        )
        y -= 24

        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, "Summary Metrics (Live Database Data)")
        y -= 16
        pdf.setFont("Helvetica", 10)
        for key, val in (report.summary_json or {}).items():
            label = key.replace("_", " ").title()
            pdf.drawString(56, y, f"- {label}: {val}")
            y -= 14
            if y < 72:
                pdf.showPage()
                y = height - 54
                pdf.setFont("Helvetica", 10)

        y -= 12
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, "Source References")
        y -= 16
        pdf.setFont("Helvetica", 9)
        for ref in (report.source_references or [])[:25]:
            line = f"[{ref.get('type', 'ref')}] {ref.get('code', '')} {ref.get('title', '')}".strip()
            pdf.drawString(56, y, line[:95])
            y -= 13
            if y < 60:
                pdf.showPage()
                y = height - 54
                pdf.setFont("Helvetica", 9)

        pdf.save()
        filename = f"reqsora_{report.report_type.lower()}_{str(report.id)[:8]}.pdf"
        return buf.getvalue(), filename
