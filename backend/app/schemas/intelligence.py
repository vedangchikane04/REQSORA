from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, TimestampedSchema


class AIAnalysisRunResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    analysis_type: str
    provider: str
    model: str
    status: str
    input_summary: str | None
    output_json: dict[str, Any] | None
    token_usage: dict[str, Any] | None
    error_message: str | None
    created_by: UUID | None
    created_at: datetime


class RequirementAISuggestionResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    requirement_id: UUID | None
    source_document_id: UUID | None
    suggested_title: str
    requirement_type: str
    intent: str | None
    acceptance_criteria: str | None
    dependencies: list[str] | None
    deliverables: list[str] | None
    constraints: list[str] | None
    ambiguities: list[str] | None
    missing_information: list[str] | None
    conflicting_requirements: list[str] | None
    client_commitments: list[str] | None
    confidence_score: float | None
    review_status: str
    reviewed_by: UUID | None
    reviewed_at: datetime | None


class SuggestionReviewRequest(BaseModel):
    decision: str = Field(..., pattern="^(ACCEPTED|DISMISSED)$")
    create_requirement_if_missing: bool = True


class RequirementAnalyzeRequest(BaseModel):
    requirement_id: UUID | None = None
    document_id: UUID | None = None


class EvidenceCreateRequest(BaseModel):
    requirement_id: UUID
    source_type: str = Field(..., min_length=2, max_length=64)
    source_identifier: str = Field(..., min_length=1, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)
    relevant_text: str | None = None
    summary: str | None = None
    evidence_status: str = Field(
        default="SUPPORTING", pattern="^(SUPPORTING|PARTIAL|CONFLICTING|MISSING)$"
    )
    confidence_score: float | None = Field(default=1.0, ge=0.0, le=1.0)
    pull_request_id: UUID | None = None
    development_event_id: UUID | None = None
    jira_issue_id: UUID | None = None
    slack_message_id: UUID | None = None
    document_chunk_id: UUID | None = None
    change_request_id: UUID | None = None


class EvidenceReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    evidence_status: str | None = Field(
        default=None, pattern="^(SUPPORTING|PARTIAL|CONFLICTING|MISSING)$"
    )


class RequirementEvidenceResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    requirement_id: UUID
    development_event_id: UUID | None
    pull_request_id: UUID | None
    jira_issue_id: UUID | None
    slack_message_id: UUID | None
    document_chunk_id: UUID | None
    change_request_id: UUID | None
    evidence_type: str
    source_type: str | None
    source_identifier: str | None
    source_url: str | None
    relevant_text: str | None
    metadata_json: dict[str, Any] | None
    summary: str | None
    evidence_status: str
    confidence_score: float | None
    ai_explanation: str | None
    review_status: str
    verified_by: UUID | None
    verified_at: datetime | None
    created_at: datetime


class TraceabilityRequirementRow(BaseModel):
    requirement_id: UUID
    requirement_code: str
    title: str
    current_status: str
    approval_status: str
    priority: str
    traceability_state: str
    evidence_count: int
    approved_evidence_count: int
    documents_count: int
    jira_issues_count: int
    github_links_count: int
    slack_links_count: int
    change_requests_count: int
    approvals_count: int
    evidence_items: list[RequirementEvidenceResponse]


class TraceabilityMatrixResponse(BaseModel):
    project_id: UUID
    total_requirements: int
    fully_supported_count: int
    partially_supported_count: int
    no_evidence_count: int
    conflicting_evidence_count: int
    awaiting_review_count: int
    rows: list[TraceabilityRequirementRow]


class ScopeDriftFindingResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    scope_version_id: UUID | None
    title: str
    description: str | None
    change_type: str
    impact_level: str
    severity: str
    status: str
    review_status: str
    detected_source: str | None
    affected_requirement_ids: list[str] | None
    evidence_refs: list[dict[str, Any]] | None
    confidence_score: float | None
    recommended_action: str | None
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    detected_at: datetime


class ScopeDriftReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(CONFIRMED|DISMISSED)$")


class RiskDetectionResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    requirement_id: UUID | None
    risk_type: str
    category: str
    severity: str
    risk_score: float | None
    title: str
    description: str | None
    contributing_factors: list[dict[str, Any]] | None
    evidence_refs: list[dict[str, Any]] | None
    recommended_mitigation: str | None
    is_blocker: bool
    status: str
    detected_at: datetime
    resolved_at: datetime | None


class RiskHistoryResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    overall_risk_score: float
    risk_level: str
    factor_breakdown: dict[str, Any] | None
    recorded_at: datetime


class ProjectRiskDashboardResponse(BaseModel):
    project_id: UUID
    overall_risk_score: float | None
    risk_level: str | None
    open_risks_count: int
    blockers_count: int
    risks: list[RiskDetectionResponse]
    history: list[RiskHistoryResponse]


class RiskStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(OPEN|MITIGATING|RESOLVED|DISMISSED)$")
