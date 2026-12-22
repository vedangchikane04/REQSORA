from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.dependencies import OrganizationContext, require_active_org_permission
from app.core.database import get_db
from app.schemas.governance import GeneratedReportResponse, ReportGenerateRequest
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=list[GeneratedReportResponse])
def list_reports(
    project_id: UUID | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("report:read")),
    db: Session = Depends(get_db),
) -> list[GeneratedReportResponse]:
    return ReportService(db).list_reports(ctx.organization.id, project_id=project_id)


@router.post(
    "/generate",
    response_model=GeneratedReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_report(
    payload: ReportGenerateRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("report:generate")),
    db: Session = Depends(get_db),
) -> GeneratedReportResponse:
    return ReportService(db).generate_report(ctx.organization.id, ctx.user.id, payload)


@router.get("/{report_id}/pdf")
def export_report_pdf(
    report_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("report:read")),
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes, filename = ReportService(db).render_pdf(ctx.organization.id, report_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
