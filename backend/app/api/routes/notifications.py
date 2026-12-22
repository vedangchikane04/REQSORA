from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import OrganizationContext, resolve_org_context
from app.core.database import get_db
from app.schemas.common import MessageResponse
from app.schemas.governance import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.schemas.n8n_integration import NotificationDeliveryResponse
from app.services.n8n_integration_service import N8nIntegrationService
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationListResponse(BaseModel):
    unread_count: int
    items: list[NotificationResponse]


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    data = NotificationService(db).list_for_user(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        unread_only=unread_only,
    )
    return NotificationListResponse(**data)


@router.post("/{notification_id}/read", response_model=MessageResponse)
def mark_notification_read(
    notification_id: UUID,
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    NotificationService(db).mark_read(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        notification_id=notification_id,
    )
    return MessageResponse(message="Notification marked as read.")


@router.post("/read-all", response_model=MessageResponse)
def mark_all_notifications_read(
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = NotificationService(db).mark_read(
        organization_id=ctx.organization.id, user_id=ctx.user.id
    )
    return MessageResponse(message=f"Marked {count} notification(s) as read.")


@router.get("/preferences", response_model=NotificationPreferenceResponse)
def get_notification_preferences(
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    return NotificationService(db).get_preferences(ctx.organization.id, ctx.user.id)


@router.put("/preferences", response_model=NotificationPreferenceResponse)
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    return NotificationService(db).update_preferences(
        ctx.organization.id, ctx.user.id, payload
    )


@router.get("/deliveries", response_model=list[NotificationDeliveryResponse])
def list_my_notification_deliveries(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrganizationContext = Depends(resolve_org_context),
    db: Session = Depends(get_db),
) -> list[NotificationDeliveryResponse]:
    return N8nIntegrationService(db).list_notification_deliveries(
        ctx.organization.id, user_id=ctx.user.id, limit=limit
    )
