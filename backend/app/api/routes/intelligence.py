from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_active_org_permission,
    require_project_permission,
)
from app.core.database import get_db
from app.models.intelligence import RiskDetection, ScopeChange
from app.schemas.intelligence import (
    AIAnalysisRunResponse,
    EvidenceCreateRequest,
    EvidenceReviewRequest,
    ProjectRiskDashboardResponse,
    RequirementAISuggestionResponse,
    RequirementAnalyzeRequest,
    RequirementEvidenceResponse,
    RiskDetectionResponse,
    RiskStatusUpdateRequest,
    ScopeDriftFindingResponse,
    ScopeDriftReviewRequest,
    SuggestionReviewRequest,
    TraceabilityMatrixResponse,
)
from app.services.intelligence_service import IntelligenceService

router = APIRouter(tags=["AI & Governance Intelligence"])


@router.post(
    "/projects/{project_id}/intelligence/requirements/analyze",
    response_model=list[RequirementAISuggestionResponse],
)
def analyze_project_requirements(
    project_id: UUID,
    payload: RequirementAnalyzeRequest | None = None,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> list[RequirementAISuggestionResponse]:
    return IntelligenceService(db).analyze_requirements_or_document(
        project=ctx.project,
        user_id=ctx.user.id,
        requirement_id=payload.requirement_id if payload else None,
        document_id=payload.document_id if payload else None,
    )


@router.get(
    "/projects/{project_id}/intelligence/suggestions",
    response_model=list[RequirementAISuggestionResponse],
)
def list_project_ai_suggestions(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[RequirementAISuggestionResponse]:
    return IntelligenceService(db).list_suggestions(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/intelligence/suggestions/{suggestion_id}/review",
    response_model=RequirementAISuggestionResponse,
)
def review_ai_suggestion(
    suggestion_id: UUID,
    payload: SuggestionReviewRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:review")),
    db: Session = Depends(get_db),
) -> RequirementAISuggestionResponse:
    return IntelligenceService(db).review_suggestion(
        organization_id=ctx.organization.id,
        suggestion_id=suggestion_id,
        user_id=ctx.user.id,
        payload=payload,
    )


@router.post(
    "/projects/{project_id}/intelligence/correlate-evidence",
    response_model=list[RequirementEvidenceResponse],
)
def correlate_project_evidence(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> list[RequirementEvidenceResponse]:
    return IntelligenceService(db).correlate_project_evidence(ctx.project, ctx.user.id)


@router.post(
    "/projects/{project_id}/evidence",
    response_model=RequirementEvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_evidence(
    project_id: UUID,
    payload: EvidenceCreateRequest,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> RequirementEvidenceResponse:
    return IntelligenceService(db).create_manual_evidence(ctx.project, ctx.user.id, payload)


@router.post(
    "/evidence/{evidence_id}/review",
    response_model=RequirementEvidenceResponse,
)
def review_evidence_item(
    evidence_id: UUID,
    payload: EvidenceReviewRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:review")),
    db: Session = Depends(get_db),
) -> RequirementEvidenceResponse:
    return IntelligenceService(db).review_evidence(
        organization_id=ctx.organization.id,
        evidence_id=evidence_id,
        user_id=ctx.user.id,
        payload=payload,
    )


@router.get(
    "/projects/{project_id}/traceability",
    response_model=TraceabilityMatrixResponse,
)
def get_project_traceability(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> TraceabilityMatrixResponse:
    return IntelligenceService(db).get_traceability_matrix(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/projects/{project_id}/intelligence/detect-scope-drift",
    response_model=list[ScopeDriftFindingResponse],
)
def detect_project_scope_drift(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> list[ScopeDriftFindingResponse]:
    return IntelligenceService(db).detect_scope_drift(ctx.project, ctx.user.id)


@router.get(
    "/projects/{project_id}/scope-drift",
    response_model=list[ScopeDriftFindingResponse],
)
def list_project_scope_drift(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[ScopeDriftFindingResponse]:
    return IntelligenceService(db).list_scope_drift(
        ctx.project.organization_id, project_id
    )


@router.get(
    "/intelligence/scope-drift",
    response_model=list[ScopeDriftFindingResponse],
)
def list_org_scope_drift(
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[ScopeDriftFindingResponse]:
    rows = list(
        db.scalars(
            select(ScopeChange)
            .where(ScopeChange.organization_id == ctx.organization.id)
            .order_by(desc(ScopeChange.detected_at))
            .limit(100)
        ).all()
    )
    return [ScopeDriftFindingResponse.model_validate(r) for r in rows]


@router.post(
    "/scope-drift/{finding_id}/review",
    response_model=ScopeDriftFindingResponse,
)
def review_scope_drift_finding(
    finding_id: UUID,
    payload: ScopeDriftReviewRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:review")),
    db: Session = Depends(get_db),
) -> ScopeDriftFindingResponse:
    return IntelligenceService(db).review_scope_drift(
        organization_id=ctx.organization.id,
        finding_id=finding_id,
        user_id=ctx.user.id,
        payload=payload,
    )


@router.post(
    "/projects/{project_id}/intelligence/analyze-risks",
    response_model=ProjectRiskDashboardResponse,
)
def analyze_project_risks(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:run")),
    db: Session = Depends(get_db),
) -> ProjectRiskDashboardResponse:
    return IntelligenceService(db).analyze_project_risks(ctx.project, ctx.user.id)


@router.get(
    "/projects/{project_id}/risks",
    response_model=ProjectRiskDashboardResponse,
)
def get_project_risks(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> ProjectRiskDashboardResponse:
    return IntelligenceService(db).get_project_risk_dashboard(
        ctx.project.organization_id, project_id
    )


@router.get("/intelligence/risks", response_model=list[RiskDetectionResponse])
def list_org_risks(
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[RiskDetectionResponse]:
    rows = list(
        db.scalars(
            select(RiskDetection)
            .where(RiskDetection.organization_id == ctx.organization.id)
            .order_by(desc(RiskDetection.detected_at))
            .limit(100)
        ).all()
    )
    return [RiskDetectionResponse.model_validate(r) for r in rows]


@router.patch("/risks/{risk_id}", response_model=RiskDetectionResponse)
def update_risk_status(
    risk_id: UUID,
    payload: RiskStatusUpdateRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:review")),
    db: Session = Depends(get_db),
) -> RiskDetectionResponse:
    return IntelligenceService(db).update_risk_status(
        organization_id=ctx.organization.id,
        risk_id=risk_id,
        user_id=ctx.user.id,
        new_status=payload.status,
    )


@router.get("/intelligence/runs", response_model=list[AIAnalysisRunResponse])
def list_ai_runs(
    project_id: UUID | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[AIAnalysisRunResponse]:
    return IntelligenceService(db).list_ai_runs(ctx.organization.id, project_id=project_id)
