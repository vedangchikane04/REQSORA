from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import OrganizationContext, require_active_org_permission
from app.core.database import get_db
from app.schemas.common import MessageResponse
from app.schemas.governance import (
    AUTOMATION_EVENT_TYPES,
    AutomationConfigCreate,
    AutomationConfigResponse,
    AutomationConfigUpdate,
    AutomationEventResponse,
    AutomationTestResponse,
    OutboundDeliveryResponse,
)
from app.schemas.n8n_integration import (
    ApprovalActivityResponse,
    AutomationErrorLogResponse,
    OutboxEventItem,
    ProjectAutomationSettingsResponse,
    ProjectAutomationSettingsUpdate,
    RetryAttemptResponse,
    RiskEscalationResponse,
)
from app.services.automation_service import AutomationService
from app.services.n8n_integration_service import N8nIntegrationService

router = APIRouter(prefix="/automations", tags=["Automation Infrastructure (n8n)"])


@router.get("/event-types", response_model=list[str])
def list_supported_event_types(
    _: OrganizationContext = Depends(require_active_org_permission("automation:read")),
) -> list[str]:
    return AUTOMATION_EVENT_TYPES


@router.get("/configs", response_model=list[AutomationConfigResponse])
def list_automation_configs(
    project_id: UUID | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[AutomationConfigResponse]:
    return AutomationService(db).list_configs(ctx.organization.id, project_id=project_id)


@router.post(
    "/configs",
    response_model=AutomationConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_automation_config(
    payload: AutomationConfigCreate,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> AutomationConfigResponse:
    return AutomationService(db).create_config(ctx.organization.id, ctx.user.id, payload)


@router.patch("/configs/{config_id}", response_model=AutomationConfigResponse)
def update_automation_config(
    config_id: UUID,
    payload: AutomationConfigUpdate,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> AutomationConfigResponse:
    return AutomationService(db).update_config(
        ctx.organization.id, config_id, ctx.user.id, payload
    )


@router.delete("/configs/{config_id}", response_model=MessageResponse)
def delete_automation_config(
    config_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    AutomationService(db).delete_config(ctx.organization.id, config_id, ctx.user.id)
    return MessageResponse(message="Automation webhook configuration deleted.")


@router.post("/configs/{config_id}/test", response_model=AutomationTestResponse)
def test_automation_config(
    config_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> AutomationTestResponse:
    return AutomationService(db).test_connection(ctx.organization.id, config_id, ctx.user.id)


@router.get("/events", response_model=list[AutomationEventResponse])
def list_automation_events(
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[AutomationEventResponse]:
    return AutomationService(db).list_events(ctx.organization.id)


@router.post("/events/{event_id}/retry", response_model=AutomationEventResponse)
def retry_automation_event(
    event_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> AutomationEventResponse:
    return AutomationService(db).retry_event(ctx.organization.id, event_id, ctx.user.id)


@router.get("/deliveries", response_model=list[OutboundDeliveryResponse])
def list_outbound_deliveries(
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[OutboundDeliveryResponse]:
    return AutomationService(db).list_deliveries(ctx.organization.id)


# --- Project Automation Settings ---
@router.get(
    "/projects/{project_id}/settings",
    response_model=ProjectAutomationSettingsResponse,
)
def get_project_automation_settings(
    project_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> ProjectAutomationSettingsResponse:
    return N8nIntegrationService(db).get_project_settings(ctx.organization.id, project_id)


@router.put(
    "/projects/{project_id}/settings",
    response_model=ProjectAutomationSettingsResponse,
)
def update_project_automation_settings(
    project_id: UUID,
    payload: ProjectAutomationSettingsUpdate,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> ProjectAutomationSettingsResponse:
    return N8nIntegrationService(db).update_project_settings(
        ctx.organization.id, project_id, ctx.user.id, payload
    )


# --- Dead-Letter Queue & Retry Attempts ---
@router.get("/dead-letter", response_model=list[OutboxEventItem])
def list_dead_letter_events(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[OutboxEventItem]:
    return N8nIntegrationService(db).list_dead_letter_events(
        ctx.organization.id, limit=limit
    )


@router.post("/dead-letter/{event_id}/requeue", response_model=OutboxEventItem)
def requeue_dead_letter_event(
    event_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> OutboxEventItem:
    return N8nIntegrationService(db).requeue_dead_letter_event(
        ctx.organization.id, event_id, actor_user_id=ctx.user.id
    )


@router.get("/events/{event_id}/attempts", response_model=list[RetryAttemptResponse])
def list_event_retry_attempts(
    event_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[RetryAttemptResponse]:
    return N8nIntegrationService(db).list_retry_attempts(ctx.organization.id, event_id)


# --- Centralized Automation Error Logs ---
@router.get("/errors", response_model=list[AutomationErrorLogResponse])
def list_automation_errors(
    include_resolved: bool = Query(default=False),
    workflow_name: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:read")),
    db: Session = Depends(get_db),
) -> list[AutomationErrorLogResponse]:
    return N8nIntegrationService(db).list_errors(
        ctx.organization.id,
        include_resolved=include_resolved,
        workflow_name=workflow_name,
        limit=limit,
    )


@router.post("/errors/{error_id}/resolve", response_model=AutomationErrorLogResponse)
def resolve_automation_error(
    error_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("automation:manage")),
    db: Session = Depends(get_db),
) -> AutomationErrorLogResponse:
    return N8nIntegrationService(db).resolve_error(
        ctx.organization.id, error_id, ctx.user.id
    )


# --- Approval Activity & Risk Escalation History ---
@router.get(
    "/approvals/{approval_id}/activities",
    response_model=list[ApprovalActivityResponse],
)
def list_approval_activities(
    approval_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("approval:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalActivityResponse]:
    return N8nIntegrationService(db).list_approval_activities(
        ctx.organization.id, approval_id
    )


@router.get(
    "/projects/{project_id}/risk-escalations",
    response_model=list[RiskEscalationResponse],
)
def list_risk_escalations(
    project_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:read")),
    db: Session = Depends(get_db),
) -> list[RiskEscalationResponse]:
    return N8nIntegrationService(db).list_risk_escalations(ctx.organization.id, project_id)


@router.post(
    "/risk-escalations/{escalation_id}/acknowledge",
    response_model=RiskEscalationResponse,
)
def acknowledge_risk_escalation(
    escalation_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("intelligence:review")),
    db: Session = Depends(get_db),
) -> RiskEscalationResponse:
    return N8nIntegrationService(db).acknowledge_risk_escalation(
        ctx.organization.id, escalation_id, ctx.user.id
    )
