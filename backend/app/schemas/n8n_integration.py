from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, TimestampedSchema


# ==============================================================================
# 1. Atomic Automation Event Reservation & Outbox
# ==============================================================================
class EventReserveRequest(BaseModel):
    organization_id: UUID
    project_id: UUID | None = None
    event_type: str = Field(..., min_length=2, max_length=80)
    idempotency_key: str = Field(..., min_length=3, max_length=200)
    entity_type: str | None = Field(default=None, max_length=64)
    entity_id: UUID | None = None
    source_workflow: str | None = Field(default=None, max_length=160)
    correlation_id: str | None = Field(default=None, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    max_attempts: int = Field(default=3, ge=1, le=10)
    lease_seconds: int = Field(default=300, ge=30, le=3600)


class EventReserveResponse(BaseModel):
    reserved: bool
    duplicate: bool = False
    reason: str
    event_id: UUID
    organization_id: UUID
    project_id: UUID | None
    event_type: str
    idempotency_key: str
    status: str
    retry_count: int
    max_attempts: int
    locked_by: str | None = None
    lease_expires_at: datetime | None = None


class EventCompleteRequest(BaseModel):
    organization_id: UUID
    status: str = Field(default="DELIVERED", pattern="^(DELIVERED|COMPLETED|SKIPPED)$")
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=1000)


class EventFailRequest(BaseModel):
    organization_id: UUID
    error_code: str = Field(default="WORKFLOW_ERROR", max_length=80)
    error_message: str = Field(..., min_length=1, max_length=2000)
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)
    retryable: bool = True


class OutboxClaimRequest(BaseModel):
    organization_id: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100)
    lease_seconds: int = Field(default=300, ge=30, le=3600)
    event_types: list[str] | None = None


class OutboxEventItem(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    event_type: str
    entity_type: str | None
    entity_id: UUID | None
    idempotency_key: str | None
    source_workflow: str | None
    correlation_id: str | None
    payload: dict[str, Any]
    status: str
    retry_count: int
    max_attempts: int
    next_retry_at: datetime | None
    locked_by: str | None
    lease_expires_at: datetime | None
    last_error_code: str | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime


# ==============================================================================
# 2. Project Automation Settings
# ==============================================================================
class ProjectAutomationSettingsUpdate(BaseModel):
    automations_enabled: bool | None = None
    deadline_monitoring_enabled: bool | None = None
    deadline_warning_days: int | None = Field(default=None, ge=1, le=90)
    risk_escalation_enabled: bool | None = None
    risk_escalation_threshold: float | None = Field(default=None, ge=0.0, le=100.0)
    scope_change_review_enabled: bool | None = None
    approval_reminders_enabled: bool | None = None
    approval_reminder_hours: int | None = Field(default=None, ge=1, le=720)
    document_extraction_enabled: bool | None = None
    github_sync_enabled: bool | None = None
    jira_sync_enabled: bool | None = None
    reporting_enabled: bool | None = None
    report_cadence: str | None = Field(default=None, pattern="^(DAILY|WEEKLY|BIWEEKLY|MONTHLY)$")
    default_channels: list[str] | None = None
    max_retry_attempts: int | None = Field(default=None, ge=1, le=10)
    custom_settings: dict[str, Any] | None = None


class ProjectAutomationSettingsResponse(OrmBaseModel):
    organization_id: UUID
    project_id: UUID
    automations_enabled: bool
    deadline_monitoring_enabled: bool
    deadline_warning_days: int
    risk_escalation_enabled: bool
    risk_escalation_threshold: float
    scope_change_review_enabled: bool
    approval_reminders_enabled: bool
    approval_reminder_hours: int
    document_extraction_enabled: bool
    github_sync_enabled: bool
    jira_sync_enabled: bool
    reporting_enabled: bool
    report_cadence: str
    default_channels: list[str] | None
    max_retry_attempts: int
    custom_settings: dict[str, Any] | None
    updated_by: UUID | None = None
    updated_at: datetime | None = None


# ==============================================================================
# 3. Notifications: Authorization, Atomic Delivery Reservation & In-App Creation
# ==============================================================================
class RecipientAuthorizeRequest(BaseModel):
    organization_id: UUID
    project_id: UUID | None = None
    event_type: str = Field(..., min_length=2, max_length=80)
    channel: str = Field(..., pattern="^(IN_APP|EMAIL|SLACK|WEBHOOK)$")
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$")
    candidate_user_ids: list[UUID] | None = None
    roles: list[str] | None = None


class AuthorizedRecipient(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    role: str


class ExcludedRecipient(BaseModel):
    user_id: UUID
    reason: str


class RecipientAuthorizeResponse(BaseModel):
    organization_id: UUID
    project_id: UUID | None
    event_type: str
    channel: str
    severity: str
    authorized: list[AuthorizedRecipient]
    excluded: list[ExcludedRecipient]


class NotificationDeliveryReserveRequest(BaseModel):
    organization_id: UUID
    project_id: UUID | None = None
    user_id: UUID
    channel: str = Field(..., pattern="^(IN_APP|EMAIL|SLACK|WEBHOOK)$")
    event_type: str = Field(..., min_length=2, max_length=80)
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$")
    idempotency_key: str = Field(..., min_length=3, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)
    metadata: dict[str, Any] = Field(default_factory=dict)


class NotificationDeliveryReserveResponse(BaseModel):
    reserved: bool
    duplicate: bool = False
    authorized: bool = True
    reason: str
    delivery_id: UUID | None = None
    idempotency_key: str
    status: str


class NotificationDeliveryCompleteRequest(BaseModel):
    organization_id: UUID
    status: str = Field(..., pattern="^(SENT|FAILED|SKIPPED)$")
    provider_message_id: str | None = Field(default=None, max_length=200)
    error_message: str | None = Field(default=None, max_length=1000)
    notification_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NotificationDeliveryResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID | None
    notification_id: UUID | None
    user_id: UUID
    channel: str
    event_type: str
    idempotency_key: str
    status: str
    attempt_count: int
    provider_message_id: str | None
    error_message: str | None
    source_workflow: str | None
    metadata_json: dict[str, Any] | None
    reserved_at: datetime
    sent_at: datetime | None


class ServiceNotificationCreateRequest(BaseModel):
    organization_id: UUID
    project_id: UUID | None = None
    user_id: UUID
    event_type: str = Field(..., min_length=2, max_length=80)
    title: str = Field(..., min_length=1, max_length=255)
    message: str = Field(..., min_length=1, max_length=4000)
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$")
    entity_type: str | None = Field(default=None, max_length=64)
    entity_id: UUID | None = None
    dedup_key: str = Field(..., min_length=3, max_length=160)
    source_workflow: str | None = Field(default=None, max_length=160)


class ServiceNotificationCreateResponse(BaseModel):
    created: bool
    duplicate: bool = False
    skipped_reason: str | None = None
    notification_id: UUID | None = None
    user_id: UUID
    dedup_key: str


# ==============================================================================
# 4. Approvals & Approval Activity
# ==============================================================================
class ServiceApprovalCreateRequest(BaseModel):
    organization_id: UUID
    approval_type: str = Field(
        default="CORRECTIVE_ACTION",
        pattern="^(CHANGE_REQUEST|CORRECTIVE_ACTION|REQUIREMENT|SCOPE_CHANGE_REVIEW)$",
    )
    title: str = Field(..., min_length=2, max_length=255)
    change_request_id: UUID | None = None
    corrective_action_id: UUID | None = None
    requirement_id: UUID | None = None
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    source_workflow: str | None = Field(default=None, max_length=160)


class ApprovalActivityCreateRequest(BaseModel):
    organization_id: UUID
    activity_type: str = Field(
        ...,
        pattern="^(REQUESTED|REMINDER_SENT|ESCALATED|COMMENT|DECIDED|SLACK_NOTIFIED|EMAIL_NOTIFIED|WORKFLOW_TRIGGERED)$",
    )
    summary: str = Field(..., min_length=2, max_length=300)
    details: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class ApprovalActivityResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    approval_id: UUID
    activity_type: str
    actor_type: str
    actor_id: UUID | None
    summary: str
    details_json: dict[str, Any] | None
    idempotency_key: str | None
    source_workflow: str | None
    created_at: datetime


class ServiceApprovalActivityCreateResponse(ApprovalActivityResponse):
    duplicate: bool = False


class ServiceApprovalCreateResponse(TimestampedSchema):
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
    duplicate: bool = False


class PendingApprovalItem(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    approval_type: str
    title: str | None
    status: str
    change_request_id: UUID | None
    corrective_action_id: UUID | None
    requirement_id: UUID | None
    age_hours: float
    created_at: datetime


# ==============================================================================
# 5. Deadline Monitoring
# ==============================================================================
class DeadlineTaskItem(BaseModel):
    task_id: UUID
    external_key: str | None
    title: str
    status: str
    due_date: date
    days_remaining: int
    is_overdue: bool
    assignee_email: str | None = None


class DeadlineProjectItem(BaseModel):
    project_id: UUID
    organization_id: UUID
    project_name: str
    project_status: str
    priority: str
    target_date: date | None
    days_remaining: int | None
    is_overdue: bool
    deadline_warning_days: int
    upcoming_tasks: list[DeadlineTaskItem]
    overdue_tasks: list[DeadlineTaskItem]
    pending_approvals_count: int


# ==============================================================================
# 6. Scope-Change Review Requests
# ==============================================================================
class ScopeChangeReviewSubmitRequest(BaseModel):
    organization_id: UUID
    scope_change_id: UUID | None = None
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    change_type: str = Field(default="EXPANSION", max_length=50)
    severity: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    detected_source: str | None = Field(default="N8N_WORKFLOW", max_length=64)
    affected_requirement_ids: list[str] = Field(default_factory=list)
    evidence_refs: list[dict[str, Any]] = Field(default_factory=list)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    recommended_action: str | None = Field(default=None, max_length=2000)
    create_approval_request: bool = True
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class ScopeChangeReviewSubmitResponse(BaseModel):
    scope_change_id: UUID
    approval_id: UUID | None = None
    review_status: str
    created: bool
    duplicate: bool = False


# ==============================================================================
# 7. Risk Assessment & Escalation History
# ==============================================================================
class RiskAssessmentItem(BaseModel):
    risk_type: str = Field(..., min_length=2, max_length=64)
    category: str = Field(default="SCOPE", max_length=64)
    severity: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    risk_score: float | None = Field(default=None, ge=0.0, le=100.0)
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=3000)
    recommended_mitigation: str | None = Field(default=None, max_length=2000)
    is_blocker: bool = False
    requirement_id: UUID | None = None
    contributing_factors: list[dict[str, Any]] = Field(default_factory=list)
    evidence_refs: list[dict[str, Any]] = Field(default_factory=list)


class RiskAssessmentSubmitRequest(BaseModel):
    organization_id: UUID
    overall_risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    factor_breakdown: dict[str, Any] = Field(default_factory=dict)
    risks: list[RiskAssessmentItem] = Field(default_factory=list)
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class RiskAssessmentSubmitResponse(BaseModel):
    risk_history_id: UUID
    created_risk_count: int
    overall_risk_score: float
    risk_level: str
    should_escalate: bool
    escalation_threshold: float
    duplicate: bool = False


class RiskEscalationCreateRequest(BaseModel):
    organization_id: UUID
    risk_detection_id: UUID | None = None
    automation_event_id: UUID | None = None
    severity: str = Field(default="HIGH", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    risk_score: float | None = Field(default=None, ge=0.0, le=100.0)
    escalation_level: int = Field(default=1, ge=1, le=5)
    channel: str = Field(default="IN_APP", pattern="^(IN_APP|EMAIL|SLACK|WEBHOOK)$")
    target_roles: list[str] = Field(default_factory=lambda: ["OWNER", "ADMIN", "PROJECT_MANAGER"])
    reason: str = Field(..., min_length=2, max_length=2000)
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class RiskEscalationResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    risk_detection_id: UUID | None
    automation_event_id: UUID | None
    severity: str
    risk_score: float | None
    escalation_level: int
    channel: str
    target_roles: list[str] | None
    reason: str
    status: str
    idempotency_key: str | None
    source_workflow: str | None
    escalated_at: datetime
    acknowledged_by: UUID | None
    acknowledged_at: datetime | None
    created_at: datetime


class ServiceRiskEscalationCreateResponse(RiskEscalationResponse):
    duplicate: bool = False


# ==============================================================================
# 8. Secure Document Retrieval & Extraction Results
# ==============================================================================
class ServiceDocumentMetadataResponse(BaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    title: str
    filename: str
    source_type: str
    mime_type: str | None
    file_size_bytes: int
    document_type: str
    processing_status: str
    current_version_number: int
    checksum_sha256: str | None
    last_processed_at: datetime | None
    content_available: bool


class ExtractedChunkInput(BaseModel):
    chunk_index: int = Field(..., ge=0)
    content: str = Field(..., min_length=1, max_length=20000)
    page_number: int | None = None
    section_title: str | None = Field(default=None, max_length=255)
    token_count: int | None = Field(default=None, ge=1)


class ExtractedRequirementSuggestionInput(BaseModel):
    suggested_title: str = Field(..., min_length=2, max_length=255)
    requirement_type: str = Field(default="FUNCTIONAL", max_length=40)
    intent: str | None = Field(default=None, max_length=3000)
    acceptance_criteria: str | None = Field(default=None, max_length=4000)
    ambiguities: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class DocumentExtractionResultRequest(BaseModel):
    organization_id: UUID
    status: str = Field(default="COMPLETED", pattern="^(COMPLETED|FAILED)$")
    document_type: str | None = Field(default=None, max_length=64)
    classification_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extracted_text: str | None = Field(default=None, max_length=500000)
    page_count: int | None = Field(default=None, ge=0)
    chunks: list[ExtractedChunkInput] = Field(default_factory=list)
    requirement_suggestions: list[ExtractedRequirementSuggestionInput] = Field(default_factory=list)
    error_message: str | None = Field(default=None, max_length=2000)
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class DocumentExtractionResultResponse(BaseModel):
    document_id: UUID
    version_number: int
    processing_status: str
    chunks_stored: int
    suggestions_created: int
    job_id: UUID
    duplicate: bool = False


# ==============================================================================
# 9. GitHub Activity Ingestion
# ==============================================================================
class GitHubPullRequestIngest(BaseModel):
    repository_name: str = Field(..., min_length=2, max_length=200)
    external_pr_number: int = Field(..., ge=1)
    external_pr_id: int | None = None
    title: str = Field(..., min_length=1, max_length=300)
    author_handle: str | None = Field(default=None, max_length=120)
    status: str = Field(default="OPEN", max_length=32)
    draft: bool = False
    base_branch: str | None = Field(default=None, max_length=120)
    head_branch: str | None = Field(default=None, max_length=120)
    url: str | None = Field(default=None, max_length=500)
    opened_at: datetime | None = None
    closed_at: datetime | None = None
    merged_at: datetime | None = None


class GitHubDevEventIngest(BaseModel):
    event_type: str = Field(..., min_length=2, max_length=80)
    external_id: str = Field(..., min_length=1, max_length=160)
    title: str = Field(..., min_length=1, max_length=300)
    author_identifier: str | None = Field(default=None, max_length=160)
    branch_name: str | None = Field(default=None, max_length=255)
    html_url: str | None = Field(default=None, max_length=500)
    occurred_at: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class GitHubActivityIngestRequest(BaseModel):
    organization_id: UUID
    github_repository_id: UUID | None = None
    pull_requests: list[GitHubPullRequestIngest] = Field(default_factory=list)
    events: list[GitHubDevEventIngest] = Field(default_factory=list)
    source_workflow: str | None = Field(default=None, max_length=160)


class GitHubActivityIngestResponse(BaseModel):
    project_id: UUID
    pull_requests_upserted: int
    events_inserted: int
    events_skipped_duplicate: int
    sync_log_id: UUID


# ==============================================================================
# 10. Jira Mappings & Sync Ingestion
# ==============================================================================
class ServiceJiraMappingItem(BaseModel):
    mapping_id: UUID
    jira_connection_id: UUID
    jira_project_id: str | None
    jira_project_key: str
    jira_project_name: str
    site_url: str | None = None
    cloud_id: str | None = None
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None


class JiraIssueIngestItem(BaseModel):
    external_issue_id: str = Field(..., min_length=1, max_length=64)
    issue_key: str = Field(..., min_length=2, max_length=64)
    issue_type: str = Field(default="Task", max_length=64)
    summary: str = Field(..., min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    status: str = Field(default="To Do", max_length=64)
    status_category: str | None = Field(default=None, max_length=32)
    priority: str | None = Field(default=None, max_length=32)
    assignee_name: str | None = Field(default=None, max_length=160)
    assignee_email: str | None = Field(default=None, max_length=320)
    reporter_name: str | None = Field(default=None, max_length=160)
    epic_key: str | None = Field(default=None, max_length=64)
    sprint_name: str | None = Field(default=None, max_length=160)
    labels: list[str] = Field(default_factory=list)
    components: list[str] = Field(default_factory=list)
    external_url: str | None = Field(default=None, max_length=500)
    due_date: date | None = None
    external_created_at: datetime | None = None
    external_updated_at: datetime | None = None


class JiraSyncIngestRequest(BaseModel):
    organization_id: UUID
    mapping_id: UUID | None = None
    status: str = Field(default="SUCCESS", pattern="^(SUCCESS|PARTIAL|FAILED)$")
    issues: list[JiraIssueIngestItem] = Field(default_factory=list)
    error_message: str | None = Field(default=None, max_length=1500)
    source_workflow: str | None = Field(default=None, max_length=160)


class JiraSyncIngestResponse(BaseModel):
    project_id: UUID
    mapping_id: UUID | None
    issues_upserted: int
    tasks_synced: int
    sync_log_id: UUID
    status: str


# ==============================================================================
# 11. Reporting Data & Report Storage
# ==============================================================================
class ProjectReportingDataResponse(BaseModel):
    organization_id: UUID
    project_id: UUID
    project_name: str
    project_status: str
    priority: str
    target_date: date | None
    generated_at: datetime
    metrics: dict[str, Any]
    source_references: list[dict[str, Any]]


class ServiceReportStoreRequest(BaseModel):
    organization_id: UUID
    report_type: str = Field(
        default="PROJECT_HEALTH",
        pattern="^(PROJECT_HEALTH|SCOPE_DRIFT|REQUIREMENT_COVERAGE|EVIDENCE_COMPLETENESS|DELIVERY_RISKS|UNTRACKED_WORK|PENDING_APPROVALS|ACTIVITY_SUMMARY)$",
    )
    title: str = Field(..., min_length=2, max_length=255)
    summary_json: dict[str, Any] = Field(default_factory=dict)
    source_references: list[dict[str, Any]] = Field(default_factory=list)
    content_format: str = Field(default="JSON", pattern="^(JSON|MARKDOWN|HTML|PDF)$")
    artifact_text: str | None = Field(default=None, max_length=500000)
    idempotency_key: str | None = Field(default=None, max_length=200)
    source_workflow: str | None = Field(default=None, max_length=160)


class ServiceReportStoreResponse(BaseModel):
    report_id: UUID
    organization_id: UUID
    project_id: UUID
    report_type: str
    title: str
    content_format: str
    has_stored_artifact: bool
    duplicate: bool = False
    generated_at: datetime


# ==============================================================================
# 12. Retry Queue, Backoff, Attempt History & Dead-Letter
# ==============================================================================
class RetryResultRequest(BaseModel):
    organization_id: UUID
    succeeded: bool
    attempt_id: UUID | None = None
    error_code: str | None = Field(default=None, max_length=80)
    error_message: str | None = Field(default=None, max_length=2000)
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)


class RetryQueueClaimRequest(BaseModel):
    organization_id: UUID | None = None
    limit: int = Field(default=25, ge=1, le=100)
    lease_seconds: int = Field(default=300, ge=30, le=3600)
    event_types: list[str] | None = None
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)


class RetryQueueClaimItem(BaseModel):
    attempt_id: UUID
    attempt_number: int
    event_id: UUID
    organization_id: UUID
    project_id: UUID | None
    event_type: str
    entity_type: str | None
    entity_id: UUID | None
    idempotency_key: str | None
    payload: dict[str, Any]
    status: str
    retry_count: int
    max_attempts: int
    locked_by: str | None
    lease_expires_at: datetime | None
    last_error_code: str | None
    last_error: str | None


class RetryDispatchRequest(BaseModel):
    organization_id: UUID
    attempt_id: UUID | None = None
    workflow_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)


class RetryDispatchResponse(BaseModel):
    event_id: UUID
    attempt_id: UUID
    attempt_number: int
    event_type: str
    handler: str
    status: str
    retry_count: int
    max_attempts: int
    backoff_seconds: int | None = None
    next_retry_at: datetime | None = None
    dead_lettered: bool = False
    error_message: str | None = None


class RetryAttemptResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    automation_event_id: UUID
    attempt_number: int
    status: str
    error_code: str | None
    error_message: str | None
    backoff_seconds: int | None
    next_retry_at: datetime | None
    workflow_name: str | None
    execution_id: str | None
    started_at: datetime
    completed_at: datetime | None


class RetryResultResponse(BaseModel):
    event_id: UUID
    status: str
    retry_count: int
    max_attempts: int
    backoff_seconds: int | None = None
    next_retry_at: datetime | None = None
    dead_lettered: bool = False
    attempt_id: UUID


# ==============================================================================
# 13. Centralized Automation Error Reporting
# ==============================================================================
class AutomationErrorReportRequest(BaseModel):
    organization_id: UUID | None = None
    project_id: UUID | None = None
    automation_event_id: UUID | None = None
    workflow_name: str = Field(..., min_length=1, max_length=160)
    workflow_id: str | None = Field(default=None, max_length=120)
    node_name: str | None = Field(default=None, max_length=160)
    execution_id: str | None = Field(default=None, max_length=160)
    error_code: str = Field(default="WORKFLOW_ERROR", max_length=80)
    severity: str = Field(default="ERROR", pattern="^(WARNING|ERROR|CRITICAL)$")
    message: str = Field(..., min_length=1, max_length=4000)
    context: dict[str, Any] = Field(default_factory=dict)
    dedup_key: str | None = Field(default=None, max_length=200)


class AutomationErrorLogResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID | None
    project_id: UUID | None
    automation_event_id: UUID | None
    workflow_name: str
    workflow_id: str | None
    node_name: str | None
    execution_id: str | None
    error_code: str
    severity: str
    sanitized_message: str
    context_json: dict[str, Any] | None
    dedup_key: str | None
    occurrence_count: int
    is_resolved: bool
    resolved_by: UUID | None
    resolved_at: datetime | None
    first_seen_at: datetime
    last_seen_at: datetime


# ==============================================================================
# 14. Additional Service-to-Service Read Schemas (P3)
# ==============================================================================
class ServiceGitHubMappingItem(BaseModel):
    mapping_id: UUID
    github_repository_id: UUID
    full_name: str
    owner_login: str
    name: str
    default_branch: str | None
    is_private: bool
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None


class ServicePendingDocumentItem(BaseModel):
    document_id: UUID
    organization_id: UUID
    project_id: UUID
    title: str
    filename: str
    source_type: str
    mime_type: str | None
    file_size_bytes: int
    processing_status: str
    current_version_number: int
    created_at: datetime


class ServiceRequirementSummaryItem(BaseModel):
    requirement_id: UUID
    requirement_code: str
    title: str
    current_status: str
    approval_status: str
    priority: str
    evidence_count: int


class ServiceEvidenceSummaryItem(BaseModel):
    evidence_id: UUID
    requirement_id: UUID
    evidence_type: str
    source_type: str | None
    source_identifier: str | None
    evidence_status: str
    review_status: str
    confidence_score: float | None


class ServiceProjectRequirementsResponse(BaseModel):
    organization_id: UUID
    project_id: UUID
    requirements: list[ServiceRequirementSummaryItem]
    evidence: list[ServiceEvidenceSummaryItem]


class ServiceNotificationPreferenceResponse(BaseModel):
    organization_id: UUID
    user_id: UUID
    in_app_enabled: bool
    email_enabled: bool
    slack_enabled: bool
    digest_enabled: bool
    min_severity: str
    muted_event_types: list[str]


# ==============================================================================
# 15. Organization/Project Listing & Report Stakeholder Notifications
# ==============================================================================
class ServiceOrganizationItem(BaseModel):
    organization_id: UUID
    name: str
    slug: str
    active_project_count: int
    automations_enabled_project_count: int
    created_at: datetime


class ServiceProjectItem(BaseModel):
    project_id: UUID
    organization_id: UUID
    name: str
    description: str | None
    status: str
    priority: str
    start_date: date | None
    target_date: date | None
    automations_enabled: bool
    deadline_monitoring_enabled: bool
    risk_escalation_enabled: bool
    reporting_enabled: bool
    created_at: datetime
    updated_at: datetime


class ProjectStakeholderItem(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    role: str
    in_app_enabled: bool
    email_enabled: bool
    slack_enabled: bool
    digest_enabled: bool
    min_severity: str
    muted_event_types: list[str]
    authorized_for_channel: bool
    skip_reason: str | None = None


class ReportNotifyRequest(BaseModel):
    organization_id: UUID
    channels: list[str] = Field(default_factory=lambda: ["IN_APP", "EMAIL"])
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$")
    roles: list[str] | None = None
    message: str | None = Field(default=None, max_length=2000)
    source_workflow: str | None = Field(default="WF-10", max_length=160)


class ReportNotifyRecipientResult(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    role: str
    channel: str
    action: str  # NOTIFIED | RESERVED | DUPLICATE | SKIPPED
    reason: str | None = None
    notification_id: UUID | None = None
    delivery_id: UUID | None = None


class ReportNotifyResponse(BaseModel):
    report_id: UUID
    project_id: UUID
    organization_id: UUID
    report_title: str
    total_authorized: int
    in_app_created: int
    deliveries_reserved: int
    duplicates: int
    skipped: int
    results: list[ReportNotifyRecipientResult]
