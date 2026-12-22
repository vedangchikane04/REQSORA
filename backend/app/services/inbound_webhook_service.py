import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.integrations_common import InboundWebhookEvent
from app.models.jira import JiraConnection, JiraProjectMapping
from app.models.mixins import utcnow
from app.models.slack import SlackChannelMapping, SlackWorkspace
from app.services.jira_service import JiraIntegrationService
from app.services.slack_service import SlackIntegrationService


class InboundWebhookService:
    """Handles signed inbound webhook verification, deduplication, and event normalization for Jira, Slack, and Drive."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def _record_delivery(
        self,
        *,
        provider: str,
        delivery_id: str,
        event_type: str,
        raw_body: bytes,
    ) -> tuple[InboundWebhookEvent | None, bool]:
        """Insert delivery row or return (None, True) if duplicate."""
        existing = self.db.scalar(
            select(InboundWebhookEvent).where(
                InboundWebhookEvent.provider == provider,
                InboundWebhookEvent.delivery_id == delivery_id,
            )
        )
        if existing is not None:
            return None, True

        ev = InboundWebhookEvent(
            provider=provider,
            delivery_id=delivery_id,
            event_type=event_type,
            signature_verified=True,
            status="RECEIVED",
            payload_hash=hashlib.sha256(raw_body).hexdigest(),
            received_at=utcnow(),
        )
        self.db.add(ev)
        try:
            self.db.flush()
            return ev, False
        except IntegrityError:
            self.db.rollback()
            return None, True

    # --- Jira Webhook ---
    def process_jira_webhook(
        self,
        *,
        raw_body: bytes,
        signature_header: str | None,
        secret_header: str | None,
        delivery_id: str | None,
    ) -> dict[str, Any]:
        secret = (self.settings.JIRA_WEBHOOK_SECRET or "").strip()
        if not secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="JIRA_WEBHOOK_SECRET is not configured.",
            )

        verified = False
        if signature_header and signature_header.startswith("sha256="):
            expected = "sha256=" + hmac.new(
                secret.encode("utf-8"), raw_body, hashlib.sha256
            ).hexdigest()
            verified = hmac.compare_digest(expected, signature_header.strip())
        elif secret_header:
            verified = hmac.compare_digest(secret, secret_header.strip())

        if not verified:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Jira webhook signature.",
            )

        try:
            payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload."
            ) from exc

        event_type = str(payload.get("webhookEvent") or "jira:event")
        dedup_id = (
            delivery_id
            or str(payload.get("timestamp") or "")
            + ":"
            + hashlib.sha256(raw_body).hexdigest()[:16]
        )
        ev, is_dup = self._record_delivery(
            provider="JIRA", delivery_id=dedup_id, event_type=event_type, raw_body=raw_body
        )
        if is_dup or ev is None:
            return {"status": "duplicate", "delivery_id": dedup_id, "processed": False}

        issue_data = payload.get("issue") or {}
        issue_key = str(issue_data.get("key") or "")
        proj_key = (
            ((issue_data.get("fields") or {}).get("project") or {}).get("key")
            or (issue_key.split("-")[0] if "-" in issue_key else "")
        )
        updated = 0
        if issue_data and proj_key:
            mappings = list(
                self.db.scalars(
                    select(JiraProjectMapping).where(
                        JiraProjectMapping.jira_project_key == str(proj_key).upper(),
                        JiraProjectMapping.sync_enabled.is_(True),
                    )
                ).all()
            )
            jira_svc = JiraIntegrationService(self.db, settings=self.settings)
            now = utcnow()
            for m in mappings:
                conn = self.db.get(JiraConnection, m.jira_connection_id)
                if conn is None or conn.status != "ACTIVE":
                    continue
                jira_svc.upsert_normalized_jira_issue(
                    organization_id=m.organization_id,
                    project_id=m.project_id,
                    conn=conn,
                    mapping=m,
                    raw_issue=issue_data,
                    synced_at=now,
                )
                ev.organization_id = m.organization_id
                updated += 1

        ev.status = "PROCESSED"
        ev.processed_at = utcnow()
        self.db.commit()
        return {
            "status": "processed",
            "delivery_id": dedup_id,
            "processed": True,
            "projects_updated": updated,
        }

    # --- Slack Events Webhook ---
    def process_slack_webhook(
        self,
        *,
        raw_body: bytes,
        timestamp_header: str | None,
        signature_header: str | None,
    ) -> dict[str, Any]:
        secret = (self.settings.SLACK_SIGNING_SECRET or "").strip()
        if not secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SLACK_SIGNING_SECRET is not configured.",
            )
        if not timestamp_header or not signature_header:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Slack signature headers.",
            )
        try:
            ts_int = int(timestamp_header)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Slack timestamp."
            ) from exc

        if abs(time.time() - ts_int) > 300:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Stale Slack webhook timestamp."
            )

        sig_basestring = f"v0:{timestamp_header}:{raw_body.decode('utf-8')}"
        expected = "v0=" + hmac.new(
            secret.encode("utf-8"), sig_basestring.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature_header.strip()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Slack signature."
            )

        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        if payload.get("type") == "url_verification":
            return {"challenge": payload.get("challenge")}

        delivery_id = str(
            payload.get("event_id") or hashlib.sha256(raw_body).hexdigest()[:32]
        )
        event_obj = payload.get("event") or {}
        event_type = str(event_obj.get("type") or payload.get("type") or "slack_event")
        ev, is_dup = self._record_delivery(
            provider="SLACK", delivery_id=delivery_id, event_type=event_type, raw_body=raw_body
        )
        if is_dup or ev is None:
            return {"status": "duplicate", "delivery_id": delivery_id, "processed": False}

        team_id = str(payload.get("team_id") or "")
        channel_id = str(event_obj.get("channel") or "")
        ingested = 0
        if team_id and channel_id and event_type == "message" and not event_obj.get("subtype"):
            ws = self.db.scalar(select(SlackWorkspace).where(SlackWorkspace.team_id == team_id))
            if ws is not None and ws.status == "ACTIVE":
                ev.organization_id = ws.organization_id
                mappings = list(
                    self.db.scalars(
                        select(SlackChannelMapping).where(
                            SlackChannelMapping.slack_workspace_id == ws.id,
                            SlackChannelMapping.channel_id == channel_id,
                            SlackChannelMapping.sync_enabled.is_(True),
                        )
                    ).all()
                )
                slack_svc = SlackIntegrationService(self.db, settings=self.settings)
                for m in mappings:
                    if slack_svc.upsert_slack_message(
                        organization_id=m.organization_id,
                        project_id=m.project_id,
                        mapping=m,
                        raw_msg=event_obj,
                        user_name=None,
                    ):
                        ingested += 1

        ev.status = "PROCESSED"
        ev.processed_at = utcnow()
        self.db.commit()
        return {
            "status": "processed",
            "delivery_id": delivery_id,
            "processed": True,
            "messages_ingested": ingested,
        }

    # --- Google Drive Push Notification ---
    def process_drive_webhook(
        self,
        *,
        channel_token: str | None,
        channel_id: str | None,
        message_number: str | None,
        resource_state: str | None,
        raw_body: bytes,
    ) -> dict[str, Any]:
        expected_token = (self.settings.GOOGLE_DRIVE_WEBHOOK_TOKEN or "").strip()
        if not expected_token:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GOOGLE_DRIVE_WEBHOOK_TOKEN is not configured.",
            )
        if not channel_token or not hmac.compare_digest(expected_token, channel_token.strip()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Google Drive webhook channel token.",
            )

        delivery_id = f"{channel_id or 'drive'}:{message_number or '0'}"
        ev, is_dup = self._record_delivery(
            provider="GOOGLE_DRIVE",
            delivery_id=delivery_id,
            event_type=resource_state or "change",
            raw_body=raw_body,
        )
        if is_dup or ev is None:
            return {"status": "duplicate", "delivery_id": delivery_id, "processed": False}

        ev.status = "PROCESSED"
        ev.processed_at = utcnow()
        self.db.commit()
        return {
            "status": "processed",
            "delivery_id": delivery_id,
            "processed": True,
            "resource_state": resource_state,
        }
