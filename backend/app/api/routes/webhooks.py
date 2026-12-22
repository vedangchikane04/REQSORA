from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.github import WebhookProcessResponse
from app.schemas.governance import N8nInboundCallbackRequest
from app.services.automation_service import AutomationService
from app.services.github_webhook_service import GitHubWebhookService
from app.services.inbound_webhook_service import InboundWebhookService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/github", response_model=WebhookProcessResponse)
async def receive_github_webhook(
    request: Request,
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_github_delivery: str = Header(..., alias="X-GitHub-Delivery"),
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
) -> WebhookProcessResponse:
    raw_body = await request.body()
    return GitHubWebhookService(db).process_webhook(
        raw_body=raw_body,
        event_name=x_github_event,
        delivery_id=x_github_delivery,
        signature_header=x_hub_signature_256,
    )


@router.post("/jira")
async def receive_jira_webhook(
    request: Request,
    x_hub_signature: str | None = Header(default=None, alias="X-Hub-Signature"),
    x_jira_webhook_secret: str | None = Header(default=None, alias="X-Jira-Webhook-Secret"),
    x_atlassian_webhook_identifier: str | None = Header(
        default=None, alias="X-Atlassian-Webhook-Identifier"
    ),
    db: Session = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    return InboundWebhookService(db).process_jira_webhook(
        raw_body=raw_body,
        signature_header=x_hub_signature,
        secret_header=x_jira_webhook_secret,
        delivery_id=x_atlassian_webhook_identifier,
    )


@router.post("/slack")
async def receive_slack_webhook(
    request: Request,
    x_slack_request_timestamp: str | None = Header(
        default=None, alias="X-Slack-Request-Timestamp"
    ),
    x_slack_signature: str | None = Header(default=None, alias="X-Slack-Signature"),
    db: Session = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    return InboundWebhookService(db).process_slack_webhook(
        raw_body=raw_body,
        timestamp_header=x_slack_request_timestamp,
        signature_header=x_slack_signature,
    )


@router.post("/google-drive")
async def receive_google_drive_webhook(
    request: Request,
    x_goog_channel_token: str | None = Header(default=None, alias="X-Goog-Channel-Token"),
    x_goog_channel_id: str | None = Header(default=None, alias="X-Goog-Channel-ID"),
    x_goog_message_number: str | None = Header(default=None, alias="X-Goog-Message-Number"),
    x_goog_resource_state: str | None = Header(default=None, alias="X-Goog-Resource-State"),
    db: Session = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    return InboundWebhookService(db).process_drive_webhook(
        channel_token=x_goog_channel_token,
        channel_id=x_goog_channel_id,
        message_number=x_goog_message_number,
        resource_state=x_goog_resource_state,
        raw_body=raw_body,
    )


@router.post("/n8n/callback")
async def receive_n8n_callback(
    request: Request,
    payload: N8nInboundCallbackRequest,
    x_reqsora_secret: str | None = Header(
        default=None, alias="X-Reqsora-Secret"
    ),
    x_deliveryguard_secret: str | None = Header(
        default=None, alias="X-DeliveryGuard-Secret"
    ),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    auth_secret = x_reqsora_secret
    if not auth_secret and settings.ALLOW_LEGACY_CALLBACK_HEADER:
        auth_secret = x_deliveryguard_secret
    raw_body = await request.body()
    return AutomationService(db, settings=settings).handle_inbound_n8n_callback(
        auth_secret=auth_secret,
        payload=payload,
        raw_body=raw_body,
    )
