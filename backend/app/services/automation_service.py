import hashlib
import hmac
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.encryption import decrypt_secret, encrypt_secret
from app.core.sanitization import redact_sensitive_data, sanitize_error_message
from app.models.automation import (
    ApprovalActivity,
    AutomationConfig,
    AutomationEvent,
    OutboundWebhookDelivery,
    ProjectAutomationSettings,
    RiskEscalation,
)
from app.models.documents import Document
from app.models.intelligence import Approval, CorrectiveAction, ScopeChange
from app.models.ai_governance import ChangeRequest, GeneratedReport
from app.models.integrations_common import InboundWebhookEvent, IntegrationSyncLog
from app.models.mixins import utcnow
from app.models.project import Project
from app.schemas.governance import (
    AutomationConfigCreate,
    AutomationConfigResponse,
    AutomationConfigUpdate,
    AutomationEventResponse,
    AutomationTestResponse,
    N8nInboundCallbackRequest,
    OutboundDeliveryResponse,
)
from app.services.audit_service import AuditService


def _sign_body(secret: str, raw_body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def calculate_backoff_seconds(attempt_number: int, settings: Settings | None = None) -> int:
    """Unified exponential backoff calculation (seconds, capped) shared across services."""
    cfg = settings or get_settings()
    base = max(1, int(cfg.N8N_RETRY_BASE_BACKOFF_SECONDS))
    cap = max(base, int(cfg.N8N_RETRY_MAX_BACKOFF_SECONDS))
    return min(cap, base * (2 ** max(0, attempt_number - 1)))


class AutomationService:
    """Manages REQSORA's n8n-ready outbox, outbound webhook delivery, retries, and callbacks."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.audit = AuditService(db)

    @staticmethod
    def _to_config_response(cfg: AutomationConfig) -> AutomationConfigResponse:
        return AutomationConfigResponse(
            id=cfg.id,
            organization_id=cfg.organization_id,
            project_id=cfg.project_id,
            name=cfg.name,
            description=cfg.description,
            trigger_event_type=cfg.trigger_event_type,
            n8n_base_url=cfg.n8n_base_url,
            webhook_url=cfg.webhook_url,
            auth_header_name=cfg.auth_header_name,
            has_shared_secret=bool(cfg.shared_secret_enc),
            enabled=cfg.enabled,
            timeout_seconds=cfg.timeout_seconds,
            max_retries=cfg.max_retries,
            last_tested_at=cfg.last_tested_at,
            last_test_status=cfg.last_test_status,
            last_executed_at=cfg.last_executed_at,
            last_delivery_status=cfg.last_delivery_status,
            last_error=cfg.last_error,
            created_by=cfg.created_by,
            created_at=cfg.created_at,
            updated_at=cfg.updated_at,
        )

    def list_configs(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[AutomationConfigResponse]:
        stmt = select(AutomationConfig).where(
            AutomationConfig.organization_id == organization_id
        )
        if project_id is not None:
            stmt = stmt.where(
                (AutomationConfig.project_id == project_id)
                | (AutomationConfig.project_id.is_(None))
            )
        rows = list(self.db.scalars(stmt.order_by(desc(AutomationConfig.updated_at))).all())
        return [self._to_config_response(c) for c in rows]

    def create_config(
        self, organization_id: UUID, user_id: UUID, payload: AutomationConfigCreate
    ) -> AutomationConfigResponse:
        cfg = AutomationConfig(
            organization_id=organization_id,
            project_id=payload.project_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            trigger_event_type=payload.trigger_event_type.strip().upper(),
            n8n_base_url=payload.n8n_base_url.strip() if payload.n8n_base_url else None,
            webhook_url=payload.webhook_url.strip(),
            auth_header_name=payload.auth_header_name.strip() or "X-Reqsora-Signature",
            shared_secret_enc=encrypt_secret(payload.shared_secret),
            enabled=payload.enabled,
            timeout_seconds=payload.timeout_seconds,
            max_retries=payload.max_retries,
            created_by=user_id,
        )
        self.db.add(cfg)
        self.db.flush()
        self.audit.record_event(
            action="automation.config_created",
            entity_type="automation_config",
            entity_id=cfg.id,
            organization_id=organization_id,
            project_id=cfg.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"name": cfg.name, "trigger_event_type": cfg.trigger_event_type},
        )
        self.db.commit()
        self.db.refresh(cfg)
        return self._to_config_response(cfg)

    def update_config(
        self,
        organization_id: UUID,
        config_id: UUID,
        user_id: UUID,
        payload: AutomationConfigUpdate,
    ) -> AutomationConfigResponse:
        cfg = self.db.scalar(
            select(AutomationConfig).where(
                AutomationConfig.id == config_id,
                AutomationConfig.organization_id == organization_id,
            )
        )
        if cfg is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation config not found."
            )
        data = payload.model_dump(exclude_unset=True)
        if "shared_secret" in data:
            secret = data.pop("shared_secret")
            if secret is not None:
                cfg.shared_secret_enc = encrypt_secret(secret)
        for k, v in data.items():
            if k == "trigger_event_type" and isinstance(v, str):
                v = v.strip().upper()
            elif isinstance(v, str):
                v = v.strip()
            setattr(cfg, k, v)

        self.audit.record_event(
            action="automation.config_updated",
            entity_type="automation_config",
            entity_id=cfg.id,
            organization_id=organization_id,
            project_id=cfg.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"enabled": cfg.enabled},
        )
        self.db.commit()
        self.db.refresh(cfg)
        return self._to_config_response(cfg)

    def delete_config(self, organization_id: UUID, config_id: UUID, user_id: UUID) -> None:
        cfg = self.db.scalar(
            select(AutomationConfig).where(
                AutomationConfig.id == config_id,
                AutomationConfig.organization_id == organization_id,
            )
        )
        if cfg is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation config not found."
            )
        name = cfg.name
        self.db.delete(cfg)
        self.audit.record_event(
            action="automation.config_deleted",
            entity_type="automation_config",
            entity_id=config_id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"name": name},
        )
        self.db.commit()

    def _post_outbound(
        self,
        *,
        url: str,
        payload: dict[str, Any],
        auth_header_name: str,
        shared_secret: str | None,
        idempotency_key: str,
        timeout_seconds: int,
    ) -> tuple[bool, int | None, str | None, str | None]:
        raw_body = json.dumps(redact_sensitive_data(payload), default=str).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Reqsora-Idempotency-Key": idempotency_key,
            "X-Reqsora-Event": str(payload.get("event_type") or ""),
        }
        outbound_api_key = (self.settings.N8N_OUTBOUND_API_KEY or "").strip()
        if outbound_api_key:
            headers["X-Reqsora-Outbound-Key"] = outbound_api_key
        signing_secret = shared_secret or (
            (self.settings.N8N_OUTBOUND_SIGNING_SECRET or "").strip() or None
        )
        if signing_secret:
            headers[auth_header_name] = _sign_body(signing_secret, raw_body)

        try:
            with httpx.Client(timeout=float(timeout_seconds)) as client:
                resp = client.post(url, content=raw_body, headers=headers)
            snippet = sanitize_error_message(resp.text, max_length=400) if resp.text else None
            if 200 <= resp.status_code < 300:
                return True, resp.status_code, snippet, None
            return (
                False,
                resp.status_code,
                snippet,
                f"Remote webhook returned HTTP {resp.status_code}",
            )
        except Exception as exc:
            return False, None, None, sanitize_error_message(str(exc), max_length=500)

    def test_connection(
        self, organization_id: UUID, config_id: UUID, user_id: UUID
    ) -> AutomationTestResponse:
        cfg = self.db.scalar(
            select(AutomationConfig).where(
                AutomationConfig.id == config_id,
                AutomationConfig.organization_id == organization_id,
            )
        )
        if cfg is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation config not found."
            )
        now = utcnow()
        secret = decrypt_secret(cfg.shared_secret_enc)
        test_payload = {
            "event_id": f"test-{cfg.id}-{int(now.timestamp())}",
            "event_type": "REQSORA_CONNECTION_TEST",
            "organization_id": str(organization_id),
            "project_id": str(cfg.project_id) if cfg.project_id else None,
            "timestamp": now.isoformat(),
            "test": True,
        }
        ok, code, _, err = self._post_outbound(
            url=cfg.webhook_url,
            payload=test_payload,
            auth_header_name=cfg.auth_header_name,
            shared_secret=secret,
            idempotency_key=test_payload["event_id"],
            timeout_seconds=cfg.timeout_seconds,
        )
        cfg.last_tested_at = now
        cfg.last_test_status = "VERIFIED" if ok else "FAILED"
        cfg.last_error = None if ok else err
        self.audit.record_event(
            action="automation.connection_tested",
            entity_type="automation_config",
            entity_id=cfg.id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"success": ok, "http_status": code, "error": err},
        )
        self.db.commit()
        return AutomationTestResponse(
            config_id=cfg.id,
            success=ok,
            http_status_code=code,
            message="Webhook handshake verified." if ok else (err or "Webhook test failed."),
            tested_at=now,
        )

    def emit_event(
        self,
        *,
        organization_id: UUID,
        project_id: UUID | None,
        event_type: str,
        entity_type: str | None,
        entity_id: UUID | None,
        safe_payload: dict[str, Any],
        dispatch_now: bool = True,
        idempotency_key: str | None = None,
    ) -> AutomationEvent:
        """Create an outbox event (respecting project settings & idempotency) and optionally dispatch."""
        now = utcnow()
        norm_type = event_type.upper()
        idem_key = idempotency_key.strip()[:200] if idempotency_key else None

        proj_settings: ProjectAutomationSettings | None = None
        if project_id is not None:
            proj_settings = self.db.scalar(
                select(ProjectAutomationSettings).where(
                    ProjectAutomationSettings.project_id == project_id,
                    ProjectAutomationSettings.organization_id == organization_id,
                )
            )
        automations_disabled = proj_settings is not None and not proj_settings.automations_enabled
        max_attempts = (
            proj_settings.max_retry_attempts
            if proj_settings is not None
            else int(self.settings.N8N_MAX_RETRIES)
        )

        # Match enabled configs to propagate effective max_retries into outbox max_attempts
        matching_configs = [
            c
            for c in self.db.scalars(
                select(AutomationConfig).where(
                    AutomationConfig.organization_id == organization_id,
                    AutomationConfig.enabled.is_(True),
                    AutomationConfig.trigger_event_type.in_([norm_type, "*"]),
                )
            ).all()
            if c.project_id is None or c.project_id == project_id
        ]
        if matching_configs:
            max_attempts = max(max_attempts, max(c.max_retries for c in matching_configs))

        ev = AutomationEvent(
            organization_id=organization_id,
            project_id=project_id,
            event_type=norm_type,
            entity_type=entity_type,
            entity_id=entity_id,
            idempotency_key=idem_key,
            payload={
                "event_type": norm_type,
                "organization_id": str(organization_id),
                "project_id": str(project_id) if project_id else None,
                "entity_type": entity_type,
                "entity_id": str(entity_id) if entity_id else None,
                "timestamp": now.isoformat(),
                **redact_sensitive_data(safe_payload),
            },
            status="SKIPPED" if automations_disabled else "PENDING",
            retry_count=0,
            max_attempts=max(1, max_attempts),
        )
        try:
            with self.db.begin_nested():
                self.db.add(ev)
                self.db.flush()
        except IntegrityError:
            if idem_key:
                existing = self.db.scalar(
                    select(AutomationEvent).where(
                        AutomationEvent.organization_id == organization_id,
                        AutomationEvent.idempotency_key == idem_key,
                    )
                )
                if existing is not None:
                    return existing
            raise

        if dispatch_now and not automations_disabled:
            self._deliver_event_to_matching_configs(ev)
        return ev

    def _deliver_event_to_matching_configs(self, ev: AutomationEvent) -> None:
        stmt = select(AutomationConfig).where(
            AutomationConfig.organization_id == ev.organization_id,
            AutomationConfig.enabled.is_(True),
            AutomationConfig.trigger_event_type.in_([ev.event_type, "*"]),
        )
        configs = [
            c
            for c in self.db.scalars(stmt).all()
            if c.project_id is None or c.project_id == ev.project_id
        ]
        if not configs:
            ev.status = "SKIPPED"
            self.db.flush()
            return

        now = utcnow()
        any_failed = False
        max_allowed = max(c.max_retries for c in configs)
        attempt_num = ev.retry_count + 1

        for cfg in configs:
            idem_key = f"{ev.id}:{cfg.id}:attempt-{attempt_num}"
            secret = decrypt_secret(cfg.shared_secret_enc)
            ok, code, snippet, err = self._post_outbound(
                url=cfg.webhook_url,
                payload={"event_id": str(ev.id), **ev.payload},
                auth_header_name=cfg.auth_header_name,
                shared_secret=secret,
                idempotency_key=idem_key,
                timeout_seconds=cfg.timeout_seconds,
            )
            delivery = OutboundWebhookDelivery(
                organization_id=ev.organization_id,
                automation_config_id=cfg.id,
                automation_event_id=ev.id,
                idempotency_key=idem_key,
                request_url=cfg.webhook_url,
                status="DELIVERED" if ok else "FAILED",
                http_status_code=code,
                response_snippet=snippet,
                attempt_number=attempt_num,
                error_message=err,
                delivered_at=now if ok else None,
            )
            self.db.add(delivery)
            cfg.last_executed_at = now
            cfg.last_delivery_status = "DELIVERED" if ok else "FAILED"
            cfg.last_error = None if ok else err
            if not ok:
                any_failed = True
                ev.last_error = err

        if not any_failed:
            ev.status = "DELIVERED"
            ev.completed_at = now
            ev.last_error = None
            ev.next_retry_at = None
        else:
            ev.retry_count = attempt_num
            ev.max_attempts = max(ev.max_attempts, max_allowed)
            if attempt_num >= max_allowed:
                ev.status = "DEAD_LETTER"
                ev.dead_lettered_at = now
                ev.next_retry_at = None
            else:
                ev.status = "RETRYING"
                backoff_secs = calculate_backoff_seconds(attempt_num, self.settings)
                ev.next_retry_at = now + timedelta(seconds=backoff_secs)
        self.db.flush()

    def retry_event(
        self, organization_id: UUID, event_id: UUID, user_id: UUID
    ) -> AutomationEventResponse:
        ev = self.db.scalar(
            select(AutomationEvent).where(
                AutomationEvent.id == event_id,
                AutomationEvent.organization_id == organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Automation event not found."
            )
        if ev.status == "DELIVERED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot retry an event that is already DELIVERED.",
            )
        if ev.status == "SKIPPED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot retry a SKIPPED event.",
            )
        self._deliver_event_to_matching_configs(ev)
        self.audit.record_event(
            action="automation.event_retried",
            entity_type="automation_event",
            entity_id=ev.id,
            organization_id=organization_id,
            project_id=ev.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"status": ev.status, "retry_count": ev.retry_count},
        )
        self.db.commit()
        self.db.refresh(ev)
        return AutomationEventResponse.model_validate(ev)

    def list_events(
        self, organization_id: UUID, limit: int = 50
    ) -> list[AutomationEventResponse]:
        rows = list(
            self.db.scalars(
                select(AutomationEvent)
                .where(AutomationEvent.organization_id == organization_id)
                .order_by(desc(AutomationEvent.created_at))
                .limit(limit)
            ).all()
        )
        return [AutomationEventResponse.model_validate(e) for e in rows]

    def list_deliveries(
        self, organization_id: UUID, limit: int = 50
    ) -> list[OutboundDeliveryResponse]:
        rows = list(
            self.db.scalars(
                select(OutboundWebhookDelivery)
                .where(OutboundWebhookDelivery.organization_id == organization_id)
                .order_by(desc(OutboundWebhookDelivery.created_at))
                .limit(limit)
            ).all()
        )
        return [OutboundDeliveryResponse.model_validate(d) for d in rows]

    def handle_inbound_n8n_callback(
        self,
        *,
        auth_secret: str | None,
        payload: N8nInboundCallbackRequest,
        raw_body: bytes,
    ) -> dict[str, Any]:
        expected = (self.settings.N8N_CALLBACK_SECRET or "").strip()
        if not expected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="N8N_CALLBACK_SECRET is not configured on the server.",
            )
        if not auth_secret or not hmac.compare_digest(expected, auth_secret.strip()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unauthorized n8n callback secret.",
            )

        # Verify tenant ownership of project_id before recording/mutating anything
        if payload.project_id is not None:
            proj = self.db.get(Project, payload.project_id)
            if proj is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found.",
                )
            if proj.organization_id != payload.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Project does not belong to the specified organization.",
                )

        # Verify tenant ownership of automation_event_id if provided
        linked_event: AutomationEvent | None = None
        if payload.automation_event_id is not None:
            linked_event = self.db.get(AutomationEvent, payload.automation_event_id)
            if linked_event is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced automation event not found.",
                )
            if linked_event.organization_id != payload.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Referenced automation event does not belong to the specified organization.",
                )

        body_hash = hashlib.sha256(raw_body).hexdigest()
        existing = self.db.scalar(
            select(InboundWebhookEvent).where(
                InboundWebhookEvent.provider == "N8N",
                InboundWebhookEvent.delivery_id == payload.delivery_id,
            )
        )
        if existing is not None:
            if existing.payload_hash and not hmac.compare_digest(existing.payload_hash, body_hash):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="delivery_id has already been used with a different payload.",
                )
            return {
                "status": "duplicate",
                "delivery_id": payload.delivery_id,
                "processed": False,
            }

        now = utcnow()
        sanitized_notes = sanitize_error_message(payload.notes, max_length=2000)
        sanitized_meta = redact_sensitive_data(payload.metadata or {})
        norm_status = payload.status.upper()

        # Pre-validate referenced entity inside tenant scope before inserting ledger row
        approval_target: Approval | None = None
        ca_target: CorrectiveAction | None = None
        scope_target: ScopeChange | None = None
        escalation_target: RiskEscalation | None = None
        doc_target: Document | None = None
        report_target: GeneratedReport | None = None
        sync_log_target: IntegrationSyncLog | None = None

        if payload.callback_type == "APPROVAL_DECISION":
            if norm_status not in {"APPROVED", "REJECTED"}:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="APPROVAL_DECISION callback status must be APPROVED or REJECTED.",
                )
            if payload.entity_id:
                approval_target = self.db.scalar(
                    select(Approval).where(
                        Approval.id == payload.entity_id,
                        Approval.organization_id == payload.organization_id,
                    )
                )
                if approval_target is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Approval record not found for organization.",
                    )
                if approval_target.status != "PENDING":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Approval is already decided with status '{approval_target.status}' and cannot be overwritten.",
                    )
                if approval_target.change_request_id:
                    cr_check = self.db.get(ChangeRequest, approval_target.change_request_id)
                    if cr_check is not None and cr_check.status in {
                        "APPROVED",
                        "REJECTED",
                        "IMPLEMENTED",
                        "CANCELLED",
                    }:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Linked change request is already decided with status '{cr_check.status}'.",
                        )
        elif payload.callback_type == "CORRECTIVE_ACTION_UPDATE" and payload.entity_id:
            ca_target = self.db.scalar(
                select(CorrectiveAction).where(
                    CorrectiveAction.id == payload.entity_id,
                    CorrectiveAction.organization_id == payload.organization_id,
                )
            )
            if ca_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Corrective action not found for organization.",
                )
        elif payload.callback_type == "SCOPE_CHANGE_REVIEW" and payload.entity_id:
            scope_target = self.db.scalar(
                select(ScopeChange).where(
                    ScopeChange.id == payload.entity_id,
                    ScopeChange.organization_id == payload.organization_id,
                )
            )
            if scope_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Scope change finding not found for organization.",
                )
        elif payload.callback_type == "RISK_ESCALATION" and payload.entity_id:
            escalation_target = self.db.scalar(
                select(RiskEscalation).where(
                    RiskEscalation.id == payload.entity_id,
                    RiskEscalation.organization_id == payload.organization_id,
                )
            )
            if escalation_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Risk escalation not found for organization.",
                )
        elif payload.callback_type == "DOCUMENT_EXTRACTION_COMPLETED" and payload.entity_id:
            doc_target = self.db.scalar(
                select(Document).where(
                    Document.id == payload.entity_id,
                    Document.organization_id == payload.organization_id,
                )
            )
            if doc_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Document not found for organization.",
                )
        elif payload.callback_type == "REPORT_GENERATED" and payload.entity_id:
            report_target = self.db.scalar(
                select(GeneratedReport).where(
                    GeneratedReport.id == payload.entity_id,
                    GeneratedReport.organization_id == payload.organization_id,
                )
            )
            if report_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Report not found for organization.",
                )
        elif payload.callback_type == "SYNC_COMPLETED" and payload.entity_id:
            sync_log_target = self.db.scalar(
                select(IntegrationSyncLog).where(
                    IntegrationSyncLog.id == payload.entity_id,
                    IntegrationSyncLog.organization_id == payload.organization_id,
                )
            )
            if sync_log_target is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Integration sync log not found for organization.",
                )

        inbound = InboundWebhookEvent(
            provider="N8N",
            delivery_id=payload.delivery_id,
            event_type=payload.callback_type,
            organization_id=payload.organization_id,
            signature_verified=True,
            status="RECEIVED",
            payload_hash=body_hash,
            received_at=now,
        )
        try:
            with self.db.begin_nested():
                self.db.add(inbound)
                self.db.flush()
        except IntegrityError:
            dup_row = self.db.scalar(
                select(InboundWebhookEvent).where(
                    InboundWebhookEvent.provider == "N8N",
                    InboundWebhookEvent.delivery_id == payload.delivery_id,
                )
            )
            if dup_row and dup_row.payload_hash and not hmac.compare_digest(
                dup_row.payload_hash, body_hash
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="delivery_id has already been used with a different payload.",
                )
            return {
                "status": "duplicate",
                "delivery_id": payload.delivery_id,
                "processed": False,
            }

        if approval_target is not None:
            approval_target.status = norm_status
            approval_target.decision_notes = sanitized_notes or approval_target.decision_notes
            approval_target.decided_at = now
            self.db.add(
                ApprovalActivity(
                    organization_id=payload.organization_id,
                    project_id=approval_target.project_id,
                    approval_id=approval_target.id,
                    activity_type="DECIDED",
                    actor_type="AUTOMATION",
                    summary=f"Callback recorded decision: {approval_target.status}",
                    details_json={
                        "notes": sanitized_notes,
                        "execution_id": payload.execution_id,
                        "metadata": sanitized_meta,
                    },
                    source_workflow=payload.workflow_name,
                )
            )
            if approval_target.change_request_id:
                cr = self.db.get(ChangeRequest, approval_target.change_request_id)
                if cr is not None and cr.organization_id == payload.organization_id:
                    cr.status = norm_status
                    cr.decision_notes = sanitized_notes
                    cr.decided_at = now

        elif ca_target is not None:
            ca_target.status = norm_status

        elif scope_target is not None:
            scope_target.review_status = norm_status
            scope_target.reviewed_at = now

        elif escalation_target is not None:
            if norm_status in {"ESCALATED", "ACKNOWLEDGED", "RESOLVED", "FAILED"}:
                escalation_target.status = norm_status
                if norm_status == "ACKNOWLEDGED":
                    escalation_target.acknowledged_at = now

        elif doc_target is not None:
            if norm_status in {"COMPLETED", "FAILED", "PROCESSING", "PENDING"}:
                doc_target.processing_status = norm_status
                if norm_status == "COMPLETED":
                    doc_target.last_processed_at = now
                    doc_target.processing_error = None
                elif norm_status == "FAILED":
                    doc_target.processing_error = sanitized_notes

        elif report_target is not None:
            # Verified report belongs to org; record completion in audit metadata only
            pass

        elif sync_log_target is not None:
            if norm_status in {"SUCCESS", "PARTIAL", "FAILED", "COMPLETED"}:
                sync_log_target.status = (
                    "SUCCESS" if norm_status == "COMPLETED" else norm_status
                )
                sync_log_target.completed_at = now
                if norm_status == "FAILED" and sanitized_notes:
                    sync_log_target.error_message = sanitized_notes

        if linked_event is not None and linked_event.status not in {
            "DELIVERED",
            "DEAD_LETTER",
            "SKIPPED",
        }:
            if norm_status in {"COMPLETED", "DELIVERED", "SUCCESS", "APPROVED", "PROCESSED"}:
                linked_event.status = "DELIVERED"
                linked_event.completed_at = now
                linked_event.locked_by = None
                linked_event.lease_expires_at = None
            elif norm_status in {"FAILED", "ERROR"}:
                linked_event.last_error_code = payload.error_code or "CALLBACK_FAILURE"
                linked_event.last_error = sanitized_notes or "Workflow callback reported failure"

        self.audit.record_event(
            action=f"n8n.callback_{payload.callback_type.lower()}",
            entity_type="inbound_webhook_event",
            entity_id=inbound.id,
            organization_id=payload.organization_id,
            project_id=payload.project_id,
            actor_type="AUTOMATION",
            metadata={
                "callback_type": payload.callback_type,
                "status": payload.status,
                "entity_id": str(payload.entity_id) if payload.entity_id else None,
                "notes": sanitized_notes,
                "workflow_name": payload.workflow_name,
                "execution_id": payload.execution_id,
                "metadata": sanitized_meta,
            },
        )
        inbound.status = "PROCESSED"
        inbound.processed_at = now
        self.db.commit()
        return {
            "status": "processed",
            "delivery_id": payload.delivery_id,
            "processed": True,
        }
