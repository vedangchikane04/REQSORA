import secrets
from datetime import timedelta
from typing import Any
from uuid import UUID

import jwt
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.integrations_common import IntegrationSyncLog
from app.models.mixins import utcnow


def create_oauth_state_token(
    *,
    purpose: str,
    organization_id: UUID,
    user_id: UUID,
    settings: Settings | None = None,
    expires_minutes: int = 15,
) -> str:
    cfg = settings or get_settings()
    now = utcnow()
    payload = {
        "type": purpose,
        "org_id": str(organization_id),
        "user_id": str(user_id),
        "nonce": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, cfg.JWT_SECRET_KEY, algorithm=cfg.JWT_ALGORITHM)


def verify_oauth_state_token(
    state: str,
    *,
    expected_purpose: str,
    settings: Settings | None = None,
) -> tuple[UUID, UUID]:
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(state, cfg.JWT_SECRET_KEY, algorithms=[cfg.JWT_ALGORITHM])
        if payload.get("type") != expected_purpose:
            raise ValueError("Invalid state token purpose")
        return UUID(payload["org_id"]), UUID(payload["user_id"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state token.",
        ) from exc


def record_sync_log(
    db: Session,
    *,
    organization_id: UUID,
    project_id: UUID | None,
    provider: str,
    sync_mode: str,
    status_val: str,
    items_synced: int = 0,
    details: dict[str, Any] | None = None,
    error_message: str | None = None,
    triggered_by_user_id: UUID | None = None,
) -> IntegrationSyncLog:
    now = utcnow()
    log = IntegrationSyncLog(
        organization_id=organization_id,
        project_id=project_id,
        provider=provider,
        sync_mode=sync_mode,
        status=status_val,
        items_synced=items_synced,
        details=details,
        error_message=error_message,
        triggered_by_user_id=triggered_by_user_id,
        started_at=now,
        completed_at=now,
    )
    db.add(log)
    db.flush()
    if status_val.upper() == "FAILED":
        try:
            from app.services.automation_service import AutomationService

            AutomationService(db).emit_event(
                organization_id=organization_id,
                project_id=project_id,
                event_type="INTEGRATION_SYNC_FAILED",
                entity_type="integration_sync_log",
                entity_id=log.id,
                safe_payload={
                    "provider": provider.upper(),
                    "sync_mode": sync_mode,
                    "error_message": (error_message or "Sync failed")[:500],
                },
                dispatch_now=False,
                idempotency_key=f"sync_failed:{provider.upper()}:{project_id or organization_id}:{now.strftime('%Y%m%d%H')}",
            )
        except Exception:
            pass
    return log


def list_sync_logs(
    db: Session,
    *,
    organization_id: UUID,
    project_id: UUID | None = None,
    provider: str | None = None,
    limit: int = 20,
) -> list[IntegrationSyncLog]:
    stmt = select(IntegrationSyncLog).where(
        IntegrationSyncLog.organization_id == organization_id
    )
    if project_id is not None:
        stmt = stmt.where(IntegrationSyncLog.project_id == project_id)
    if provider:
        stmt = stmt.where(IntegrationSyncLog.provider == provider.upper())
    stmt = stmt.order_by(desc(IntegrationSyncLog.started_at)).limit(limit)
    return list(db.scalars(stmt).all())
