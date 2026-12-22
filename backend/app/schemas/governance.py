from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, TimestampedSchema


# --- Change Requests ---
class ChangeRequestCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=6000)
    source_type: str = Field(default="INTERNAL", max_length=64)
    affected_requirement_ids: list[str] = Field(default_factory=list)
    scope_impact: str | None = Field(default=None, max_length=3000)
    schedule_impact: str | None = Field(default=None, max_length=2000)
    cost_impact: str | None = Field(default=None, max_length=200)
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    submit_immediately: bool = False


class ChangeRequestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=6000)
    affected_requirement_ids: list[str] | None = None
    scope_impact: str | None = Field(default=None, max_length=3000)
    schedule_impact: str | None = Field(default=None, max_length=2000)
    cost_impact: str | None = Field(default=None, max_length=200)
    status: str | None = Field(
        default=None,
        pattern="^(DRAFT|SUBMITTED|UNDER_REVIEW|IMPLEMENTED|CANCELLED)$",
    )


class ChangeRequestDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    decision_notes: str | None = Field(default=None, max_length=2000)


class ChangeRequestResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    title: str
    description: str | None
    requester_user_id: UUID | None
    requester_name: str | None
    source_type: str
    affected_requirement_ids: list[str] | None
    scope_impact: str | None
    schedule_impact: str | None
    cost_impact: str | None
    ai_impact_analysis: dict[str, Any] | None
    supporting_evidence: list[dict[str, Any]] | None
    status: str
    decided_by: UUID | None
    decision_notes: str | None
    decided_at: datetime | None


# --- Approvals ---
class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    decision_notes: str | None = Field(default=None, max_length=2000)


class ApprovalResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    corrective_action_id: UUID | None
    change_request_id: UUID | None
    requirement_id: UUID | None
    approval_type: str
    title: str | None
    source_metadata: dict[str, Any] | None
    requested_by: UUID | None
    approver_id: UUID | None
    status: str
    decision_notes: str | None
    decided_at: datetime | None


# --- Automation / n8n Infrastructure ---
AUTOMATION_EVENT_TYPES = [
    "SCOPE_DRIFT_DETECTED",
    "HIGH_RISK_DETECTED",
    "CRITICAL_RISK_DETECTED",
    "EVIDENCE_MISSING",
    "CHANGE_REQUEST_SUBMITTED",
    "APPROVAL_REQUIRED",
    "APPROVAL_COMPLETED",
    "PROJECT_HEALTH_CHANGED",
    "DEADLINE_APPROACHING",
    "INTEGRATION_SYNC_FAILED",
    "BLOCKER_CREATED",
    "BLOCKER_RESOLVED",
    "*",
]


class AutomationConfigCreate(BaseModel):
    project_id: UUID | None = None
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    trigger_event_type: str = Field(..., min_length=1, max_length=80)
    n8n_base_url: str | None = Field(default=None, max_length=500)
    webhook_url: str = Field(..., min_length=8, max_length=500)
    auth_header_name: str = Field(default="X-Reqsora-Signature", max_length=120)
    shared_secret: str | None = Field(default=None, max_length=500)
    enabled: bool = True
    timeout_seconds: int = Field(default=15, ge=2, le=60)
    max_retries: int = Field(default=3, ge=0, le=10)


class AutomationConfigUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    trigger_event_type: str | None = Field(default=None, min_length=1, max_length=80)
    n8n_base_url: str | None = Field(default=None, max_length=500)
    webhook_url: str | None = Field(default=None, min_length=8, max_length=500)
    auth_header_name: str | None = Field(default=None, max_length=120)
    shared_secret: str | None = Field(default=None, max_length=500)
    enabled: bool | None = None
    timeout_seconds: int | None = Field(default=None, ge=2, le=60)
    max_retries: int | None = Field(default=None, ge=0, le=10)


class AutomationConfigResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID | None
    name: str
    description: str | None
    trigger_event_type: str
    n8n_base_url: str | None
    webhook_url: str
    auth_header_name: str
    has_shared_secret: bool = False
    enabled: bool
    timeout_seconds: int
    max_retries: int
    last_tested_at: datetime | None
    last_test_status: str | None
    last_executed_at: datetime | None
    last_delivery_status: str | None
    last_error: str | None
    created_by: UUID | None


class AutomationEventResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    event_type: str
    entity_type: str | None
    entity_id: UUID | None
    payload: dict[str, Any]
    status: str
    retry_count: int
    next_retry_at: datetime | None
    last_error: str | None
    created_at: datetime


class OutboundDeliveryResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    automation_config_id: UUID | None
    automation_event_id: UUID | None
    idempotency_key: str
    request_url: str
    status: str
    http_status_code: int | None
    response_snippet: str | None
    attempt_number: int
    error_message: str | None
    delivered_at: datetime | None
    created_at: datetime


class AutomationTestResponse(BaseModel):
    config_id: UUID
    success: bool
    http_status_code: int | None
    message: str
    tested_at: datetime


class N8nInboundCallbackRequest(BaseModel):
    delivery_id: str = Field(..., min_length=3, max_length=160)
    organization_id: UUID
    project_id: UUID | None = None
    automation_event_id: UUID | None = None
    callback_type: str = Field(
        ...,
        pattern="^(APPROVAL_DECISION|WORKFLOW_RESULT|NOTIFICATION_RESULT|CORRECTIVE_ACTION_UPDATE|AUTOMATION_STATUS|SCOPE_CHANGE_REVIEW|RISK_ESCALATION|DOCUMENT_EXTRACTION_COMPLETED|REPORT_GENERATED|SYNC_COMPLETED)$",
    )
    entity_id: UUID | None = None
    status: str = Field(..., min_length=1, max_length=64)
    notes: str | None = Field(default=None, max_length=2000)
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)
    error_code: str | None = Field(default=None, max_length=80)
    metadata: dict[str, Any] = Field(default_factory=dict)


# --- Notifications ---
class NotificationResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    user_id: UUID
    event_type: str
    title: str
    message: str
    severity: str
    entity_type: str | None
    entity_id: UUID | None
    is_read: bool
    read_at: datetime | None
    email_status: str
    created_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool = True
    email_enabled: bool = True
    slack_enabled: bool = True
    digest_enabled: bool = False
    min_severity: str = Field(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$")
    muted_event_types: list[str] = Field(default_factory=list)


class NotificationPreferenceResponse(OrmBaseModel):
    organization_id: UUID
    user_id: UUID
    in_app_enabled: bool
    email_enabled: bool
    slack_enabled: bool = True
    digest_enabled: bool = False
    min_severity: str = "INFO"
    muted_event_types: list[str] | None


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    project_id: UUID | None = None
    report_type: str = Field(
        default="PROJECT_HEALTH",
        pattern="^(PROJECT_HEALTH|SCOPE_DRIFT|REQUIREMENT_COVERAGE|EVIDENCE_COMPLETENESS|DELIVERY_RISKS|UNTRACKED_WORK|PENDING_APPROVALS|ACTIVITY_SUMMARY)$",
    )
    title: str | None = Field(default=None, max_length=255)


class GeneratedReportResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    report_type: str
    title: str
    summary_json: dict[str, Any]
    source_references: list[dict[str, Any]] | None
    generated_by_user_id: UUID | None
    generated_at: datetime
