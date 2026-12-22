from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import N8nServiceContext, require_n8n_service_auth
from app.core.database import get_db
from app.schemas.governance import ApprovalResponse
from app.schemas.intelligence import ScopeDriftFindingResponse
from app.schemas.n8n_integration import (
    ApprovalActivityCreateRequest,
    ApprovalActivityResponse,
    AutomationErrorLogResponse,
    AutomationErrorReportRequest,
    DeadlineProjectItem,
    DocumentExtractionResultRequest,
    DocumentExtractionResultResponse,
    EventCompleteRequest,
    EventFailRequest,
    EventReserveRequest,
    EventReserveResponse,
    GitHubActivityIngestRequest,
    GitHubActivityIngestResponse,
    JiraSyncIngestRequest,
    JiraSyncIngestResponse,
    NotificationDeliveryCompleteRequest,
    NotificationDeliveryReserveRequest,
    NotificationDeliveryReserveResponse,
    NotificationDeliveryResponse,
    OutboxClaimRequest,
    OutboxEventItem,
    PendingApprovalItem,
    ProjectAutomationSettingsResponse,
    ProjectReportingDataResponse,
    ProjectStakeholderItem,
    RecipientAuthorizeRequest,
    RecipientAuthorizeResponse,
    ReportNotifyRequest,
    ReportNotifyResponse,
    RetryAttemptResponse,
    RetryDispatchRequest,
    RetryDispatchResponse,
    RetryQueueClaimItem,
    RetryQueueClaimRequest,
    RetryResultRequest,
    RetryResultResponse,
    RiskAssessmentSubmitRequest,
    RiskAssessmentSubmitResponse,
    RiskEscalationCreateRequest,
    RiskEscalationResponse,
    ScopeChangeReviewSubmitRequest,
    ScopeChangeReviewSubmitResponse,
    ServiceApprovalActivityCreateResponse,
    ServiceApprovalCreateRequest,
    ServiceApprovalCreateResponse,
    ServiceDocumentMetadataResponse,
    ServiceGitHubMappingItem,
    ServiceJiraMappingItem,
    ServiceNotificationCreateRequest,
    ServiceNotificationCreateResponse,
    ServiceNotificationPreferenceResponse,
    ServiceOrganizationItem,
    ServicePendingDocumentItem,
    ServiceProjectItem,
    ServiceProjectRequirementsResponse,
    ServiceReportStoreRequest,
    ServiceReportStoreResponse,
    ServiceRiskEscalationCreateResponse,
)
from app.services.n8n_integration_service import N8nIntegrationService

router = APIRouter(
    prefix="/internal/n8n",
    tags=["n8n Service Integration"],
)


def _worker_id(ctx: N8nServiceContext, x_worker_id: str | None = None) -> str:
    if x_worker_id and x_worker_id.strip():
        return x_worker_id.strip()[:160]
    parts = [p for p in [ctx.workflow_name, ctx.execution_id] if p]
    return ":".join(parts) if parts else "n8n-worker"


# --- 1. Atomic Event Reservation & Outbox ---
@router.post("/events/reserve", response_model=EventReserveResponse)
def reserve_automation_event(
    payload: EventReserveRequest,
    x_worker_id: str | None = Header(default=None, alias="X-Worker-ID"),
    ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> EventReserveResponse:
    return N8nIntegrationService(db).reserve_event(
        payload, worker_id=_worker_id(ctx, x_worker_id)
    )


@router.post("/events/{event_id}/complete", response_model=OutboxEventItem)
def complete_automation_event(
    event_id: UUID,
    payload: EventCompleteRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> OutboxEventItem:
    return N8nIntegrationService(db).complete_event(event_id, payload)


@router.post("/events/{event_id}/fail", response_model=RetryResultResponse)
def fail_automation_event(
    event_id: UUID,
    payload: EventFailRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> RetryResultResponse:
    return N8nIntegrationService(db).fail_event(event_id, payload)


@router.post("/outbox/claim", response_model=list[OutboxEventItem])
def claim_outbox_events(
    payload: OutboxClaimRequest,
    x_worker_id: str | None = Header(default=None, alias="X-Worker-ID"),
    ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[OutboxEventItem]:
    return N8nIntegrationService(db).claim_outbox_events(
        payload, worker_id=_worker_id(ctx, x_worker_id)
    )


# --- 2. Project Automation Settings ---
@router.get(
    "/projects/{project_id}/settings",
    response_model=ProjectAutomationSettingsResponse,
)
def get_n8n_project_settings(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ProjectAutomationSettingsResponse:
    return N8nIntegrationService(db).get_project_settings(organization_id, project_id)


# --- 3. Notifications: Authorization, Atomic Delivery Reservation & In-App ---
@router.post(
    "/notifications/authorize-recipients",
    response_model=RecipientAuthorizeResponse,
)
def authorize_notification_recipients(
    payload: RecipientAuthorizeRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> RecipientAuthorizeResponse:
    return N8nIntegrationService(db).authorize_recipients(payload)


@router.post(
    "/notifications/deliveries/reserve",
    response_model=NotificationDeliveryReserveResponse,
)
def reserve_notification_delivery(
    payload: NotificationDeliveryReserveRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> NotificationDeliveryReserveResponse:
    return N8nIntegrationService(db).reserve_notification_delivery(payload)


@router.post(
    "/notifications/deliveries/{delivery_id}/complete",
    response_model=NotificationDeliveryResponse,
)
def complete_notification_delivery(
    delivery_id: UUID,
    payload: NotificationDeliveryCompleteRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> NotificationDeliveryResponse:
    return N8nIntegrationService(db).complete_notification_delivery(delivery_id, payload)


@router.post(
    "/notifications/in-app",
    response_model=ServiceNotificationCreateResponse,
)
def create_in_app_notification(
    payload: ServiceNotificationCreateRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceNotificationCreateResponse:
    return N8nIntegrationService(db).create_in_app_notification(payload)


@router.get(
    "/notifications/deliveries",
    response_model=list[NotificationDeliveryResponse],
)
def list_service_notification_deliveries(
    organization_id: UUID = Query(...),
    user_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[NotificationDeliveryResponse]:
    return N8nIntegrationService(db).list_notification_deliveries(
        organization_id, user_id=user_id, limit=limit
    )


# --- 4. Approvals & Approval Activity ---
@router.get("/approvals/pending", response_model=list[PendingApprovalItem])
def list_pending_approvals_for_n8n(
    organization_id: UUID = Query(...),
    project_id: UUID | None = Query(default=None),
    min_age_hours: float = Query(default=0.0, ge=0.0),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[PendingApprovalItem]:
    return N8nIntegrationService(db).list_pending_approvals(
        organization_id, project_id=project_id, min_age_hours=min_age_hours
    )


@router.post(
    "/projects/{project_id}/approvals",
    response_model=ServiceApprovalCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approval_request_for_n8n(
    project_id: UUID,
    payload: ServiceApprovalCreateRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceApprovalCreateResponse:
    approval, is_dup = N8nIntegrationService(db).create_approval_request(project_id, payload)
    base = ApprovalResponse.model_validate(approval).model_dump()
    return ServiceApprovalCreateResponse(**base, duplicate=is_dup)


@router.post(
    "/approvals/{approval_id}/activities",
    response_model=ServiceApprovalActivityCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_approval_activity_for_n8n(
    approval_id: UUID,
    payload: ApprovalActivityCreateRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceApprovalActivityCreateResponse:
    act, is_dup = N8nIntegrationService(db).record_approval_activity(approval_id, payload)
    return ServiceApprovalActivityCreateResponse(**act.model_dump(), duplicate=is_dup)


# --- 5. Deadline Monitoring ---
@router.get("/deadlines", response_model=list[DeadlineProjectItem])
def list_org_deadlines_for_n8n(
    organization_id: UUID = Query(...),
    window_days: int | None = Query(default=None, ge=1, le=90),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[DeadlineProjectItem]:
    return N8nIntegrationService(db).list_org_deadlines(
        organization_id, window_days=window_days
    )


@router.get(
    "/projects/{project_id}/deadlines",
    response_model=DeadlineProjectItem,
)
def get_project_deadlines_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    window_days: int | None = Query(default=None, ge=1, le=90),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> DeadlineProjectItem:
    return N8nIntegrationService(db).get_project_deadlines(
        organization_id, project_id, window_days=window_days
    )


# --- 6. Scope-Change Review Requests ---
@router.get(
    "/projects/{project_id}/scope-changes/pending",
    response_model=list[ScopeDriftFindingResponse],
)
def list_pending_scope_changes_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ScopeDriftFindingResponse]:
    rows = N8nIntegrationService(db).list_pending_scope_changes(organization_id, project_id)
    return [ScopeDriftFindingResponse.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/scope-changes/review-request",
    response_model=ScopeChangeReviewSubmitResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_scope_change_review_request(
    project_id: UUID,
    payload: ScopeChangeReviewSubmitRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ScopeChangeReviewSubmitResponse:
    return N8nIntegrationService(db).submit_scope_change_review(project_id, payload)


# --- 7. Risk Assessment & Escalation History ---
@router.post(
    "/projects/{project_id}/risks/assessments",
    response_model=RiskAssessmentSubmitResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_risk_assessment(
    project_id: UUID,
    payload: RiskAssessmentSubmitRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> RiskAssessmentSubmitResponse:
    return N8nIntegrationService(db).submit_risk_assessment(project_id, payload)


@router.post(
    "/projects/{project_id}/risks/escalations",
    response_model=ServiceRiskEscalationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_risk_escalation(
    project_id: UUID,
    payload: RiskEscalationCreateRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceRiskEscalationCreateResponse:
    row, is_dup = N8nIntegrationService(db).record_risk_escalation(project_id, payload)
    return ServiceRiskEscalationCreateResponse(**row.model_dump(), duplicate=is_dup)


@router.get(
    "/projects/{project_id}/risks/escalations",
    response_model=list[RiskEscalationResponse],
)
def list_project_risk_escalations_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[RiskEscalationResponse]:
    return N8nIntegrationService(db).list_risk_escalations(organization_id, project_id)


# --- 8. Secure Document Retrieval & Extraction Result Submission ---
@router.get(
    "/documents/pending",
    response_model=list[ServicePendingDocumentItem],
)
def list_pending_documents_for_n8n(
    organization_id: UUID = Query(...),
    project_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ServicePendingDocumentItem]:
    return N8nIntegrationService(db).list_pending_documents(
        organization_id, project_id=project_id, limit=limit
    )


@router.get(
    "/documents/{document_id}",
    response_model=ServiceDocumentMetadataResponse,
)
def get_document_metadata_for_n8n(
    document_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceDocumentMetadataResponse:
    return N8nIntegrationService(db).get_document_metadata(organization_id, document_id)


@router.get("/documents/{document_id}/content")
def get_document_content_for_n8n(
    document_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> Response:
    raw_bytes, safe_filename, mime_type = N8nIntegrationService(db).get_document_content(
        organization_id, document_id
    )
    return Response(
        content=raw_bytes,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/documents/{document_id}/extraction-results",
    response_model=DocumentExtractionResultResponse,
)
def submit_document_extraction_results(
    document_id: UUID,
    payload: DocumentExtractionResultRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> DocumentExtractionResultResponse:
    return N8nIntegrationService(db).submit_document_extraction_results(document_id, payload)


# --- 9. GitHub Activity Recording ---
@router.post(
    "/projects/{project_id}/github/activity",
    response_model=GitHubActivityIngestResponse,
)
def ingest_github_activity_for_n8n(
    project_id: UUID,
    payload: GitHubActivityIngestRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> GitHubActivityIngestResponse:
    return N8nIntegrationService(db).ingest_github_activity(project_id, payload)


# --- 10. Jira Mappings & Sync ---
@router.get(
    "/projects/{project_id}/jira/mappings",
    response_model=list[ServiceJiraMappingItem],
)
def get_jira_mappings_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ServiceJiraMappingItem]:
    return N8nIntegrationService(db).get_project_jira_mappings(organization_id, project_id)


@router.post(
    "/projects/{project_id}/jira/sync-results",
    response_model=JiraSyncIngestResponse,
)
def ingest_jira_sync_results_for_n8n(
    project_id: UUID,
    payload: JiraSyncIngestRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> JiraSyncIngestResponse:
    return N8nIntegrationService(db).ingest_jira_sync_results(project_id, payload)


# --- 11. Project Reporting Data & Report Storage ---
@router.get(
    "/projects/{project_id}/reporting-data",
    response_model=ProjectReportingDataResponse,
)
def get_project_reporting_data_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ProjectReportingDataResponse:
    return N8nIntegrationService(db).get_project_reporting_data(organization_id, project_id)


@router.post(
    "/projects/{project_id}/reports",
    response_model=ServiceReportStoreResponse,
    status_code=status.HTTP_201_CREATED,
)
def store_generated_report_for_n8n(
    project_id: UUID,
    payload: ServiceReportStoreRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceReportStoreResponse:
    return N8nIntegrationService(db).store_generated_report(project_id, payload)


# --- 12. Retry Queue, Backoff, Attempt History & Dead-Letter ---
@router.get("/retry-queue", response_model=list[OutboxEventItem])
def list_retry_queue_for_n8n(
    organization_id: UUID | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    claim: bool = Query(default=False),
    x_worker_id: str | None = Header(default=None, alias="X-Worker-ID"),
    ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[OutboxEventItem]:
    return N8nIntegrationService(db).list_retry_eligible_events(
        organization_id=organization_id,
        limit=limit,
        claim=claim,
        worker_id=_worker_id(ctx, x_worker_id),
    )


@router.post("/retry-queue/claim", response_model=list[RetryQueueClaimItem])
def claim_retry_queue_for_n8n(
    payload: RetryQueueClaimRequest,
    x_worker_id: str | None = Header(default=None, alias="X-Worker-ID"),
    ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[RetryQueueClaimItem]:
    return N8nIntegrationService(db).claim_retry_queue_events(
        payload, worker_id=_worker_id(ctx, x_worker_id)
    )


@router.post(
    "/retry-queue/{event_id}/dispatch",
    response_model=RetryDispatchResponse,
)
def dispatch_retry_queue_event(
    event_id: UUID,
    payload: RetryDispatchRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> RetryDispatchResponse:
    return N8nIntegrationService(db).dispatch_retry_event(event_id, payload)


@router.post(
    "/retry-queue/{event_id}/result",
    response_model=RetryResultResponse,
)
def record_retry_queue_result(
    event_id: UUID,
    payload: RetryResultRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> RetryResultResponse:
    return N8nIntegrationService(db).record_retry_result(event_id, payload)


@router.get("/dead-letter", response_model=list[OutboxEventItem])
def list_dead_letter_for_n8n(
    organization_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[OutboxEventItem]:
    return N8nIntegrationService(db).list_dead_letter_events(
        organization_id=organization_id, limit=limit
    )


@router.get(
    "/events/{event_id}/attempts",
    response_model=list[RetryAttemptResponse],
)
def list_event_attempts_for_n8n(
    event_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[RetryAttemptResponse]:
    return N8nIntegrationService(db).list_retry_attempts(organization_id, event_id)


# --- 13. Centralized Automation Error Reporting ---
@router.post(
    "/errors",
    response_model=AutomationErrorLogResponse,
    status_code=status.HTTP_201_CREATED,
)
def report_automation_error(
    payload: AutomationErrorReportRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> AutomationErrorLogResponse:
    return N8nIntegrationService(db).report_error(payload)


@router.get("/errors", response_model=list[AutomationErrorLogResponse])
def list_automation_errors_for_n8n(
    organization_id: UUID = Query(...),
    include_resolved: bool = Query(default=False),
    workflow_name: str | None = Query(default=None),
    severity: str | None = Query(default=None, pattern="^(WARNING|ERROR|CRITICAL)$"),
    limit: int = Query(default=50, ge=1, le=200),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[AutomationErrorLogResponse]:
    return N8nIntegrationService(db).list_errors(
        organization_id,
        include_resolved=include_resolved,
        workflow_name=workflow_name,
        severity=severity,
        limit=limit,
    )


# --- 14. Additional Service-to-Service Endpoints (P3) ---
@router.post("/deadlines/emit-events")
def emit_deadline_approaching_events(
    organization_id: UUID = Query(...),
    window_days: int | None = Query(default=None, ge=1, le=90),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> dict:
    return N8nIntegrationService(db).emit_deadline_events(
        organization_id, window_days=window_days
    )


@router.get(
    "/projects/{project_id}/github/mappings",
    response_model=list[ServiceGitHubMappingItem],
)
def get_github_mappings_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ServiceGitHubMappingItem]:
    return N8nIntegrationService(db).list_project_github_mappings(organization_id, project_id)


@router.get("/reports/{report_id}/artifact")
def get_report_artifact_for_n8n(
    report_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> Response:
    content, filename, media_type = N8nIntegrationService(db).get_report_artifact(
        organization_id, report_id
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/projects/{project_id}/requirements",
    response_model=ServiceProjectRequirementsResponse,
)
def get_project_requirements_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceProjectRequirementsResponse:
    return N8nIntegrationService(db).list_project_requirements_and_evidence(
        organization_id, project_id
    )


@router.get(
    "/notifications/preferences/{user_id}",
    response_model=ServiceNotificationPreferenceResponse,
)
def get_user_notification_preferences_for_n8n(
    user_id: UUID,
    organization_id: UUID = Query(...),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ServiceNotificationPreferenceResponse:
    return N8nIntegrationService(db).get_user_notification_preferences(
        organization_id, user_id
    )


# --- 15. Organization Resolution, Project Listing & Report Notifications ---
@router.get("/organizations", response_model=list[ServiceOrganizationItem])
def list_organizations_for_n8n(
    with_active_projects_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ServiceOrganizationItem]:
    return N8nIntegrationService(db).list_organizations(
        with_active_projects_only=with_active_projects_only, limit=limit
    )


@router.get("/projects", response_model=list[ServiceProjectItem])
def list_projects_for_n8n(
    organization_id: UUID = Query(...),
    status_filter: str | None = Query(default=None, alias="status"),
    include_completed: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ServiceProjectItem]:
    return N8nIntegrationService(db).list_projects(
        organization_id,
        status_filter=status_filter,
        include_completed=include_completed,
        limit=limit,
    )


@router.get(
    "/projects/{project_id}/stakeholders",
    response_model=list[ProjectStakeholderItem],
)
def list_project_stakeholders_for_n8n(
    project_id: UUID,
    organization_id: UUID = Query(...),
    event_type: str = Query(default="REPORT_GENERATED"),
    channel: str = Query(default="EMAIL", pattern="^(IN_APP|EMAIL|SLACK|WEBHOOK)$"),
    severity: str = Query(default="INFO", pattern="^(INFO|WARNING|HIGH|CRITICAL)$"),
    roles: str | None = Query(default=None, description="Comma-separated roles filter"),
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> list[ProjectStakeholderItem]:
    role_list = [r.strip() for r in roles.split(",") if r.strip()] if roles else None
    return N8nIntegrationService(db).list_project_stakeholders(
        organization_id,
        project_id,
        event_type=event_type,
        channel=channel,
        severity=severity,
        roles=role_list,
    )


@router.post(
    "/projects/{project_id}/reports/{report_id}/notify",
    response_model=ReportNotifyResponse,
)
def notify_report_stakeholders_for_n8n(
    project_id: UUID,
    report_id: UUID,
    payload: ReportNotifyRequest,
    _: N8nServiceContext = Depends(require_n8n_service_auth),
    db: Session = Depends(get_db),
) -> ReportNotifyResponse:
    return N8nIntegrationService(db).notify_report_stakeholders(
        project_id, report_id, payload
    )
