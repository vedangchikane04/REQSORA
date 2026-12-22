import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class AutomationConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configuration for connecting REQSORA events to manually built n8n Cloud webhooks."""

    __tablename__ = "automation_configs"
    __table_args__ = (
        Index("ix_automation_configs_org_proj", "organization_id", "project_id"),
        Index("ix_automation_configs_trigger", "organization_id", "trigger_event_type"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    trigger_event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    n8n_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    webhook_url: Mapped[str] = mapped_column(String(500), nullable=False)
    auth_header_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="X-Reqsora-Signature"
    )
    shared_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    last_tested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_test_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_delivery_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class AutomationEvent(UUIDPrimaryKeyMixin, Base):
    """Reliable transactional outbox event awaiting or delivered to n8n webhooks."""

    __tablename__ = "automation_events"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_automation_events_org_idem"
        ),
        Index("ix_automation_events_org_status", "organization_id", "status"),
        Index("ix_automation_events_proj_created", "project_id", "created_at"),
        Index("ix_automation_events_retry_due", "status", "next_retry_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_workflow: Mapped[str | None] = mapped_column(String(160), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    locked_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dead_lettered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class OutboundWebhookDelivery(UUIDPrimaryKeyMixin, Base):
    """Delivery attempt log for outbound n8n webhooks."""

    __tablename__ = "outbound_webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_outbound_webhook_idempotency"),
        Index("ix_outbound_deliveries_org_created", "organization_id", "created_at"),
        Index("ix_outbound_deliveries_cfg", "automation_config_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    automation_config_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_configs.id", ondelete="SET NULL"),
        nullable=True,
    )
    automation_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    request_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Notification(UUIDPrimaryKeyMixin, Base):
    """In-app & email-tracked user notifications with retry deduplication."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "user_id", "dedup_key", name="uq_notifications_org_user_dedup"
        ),
        Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),
        Index("ix_notifications_org", "organization_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="INFO")
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    dedup_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_status: Mapped[str] = mapped_column(String(32), nullable=False, default="SKIPPED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class NotificationPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user and organization notification channel preferences."""

    __tablename__ = "notification_preferences"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_notif_prefs_org_user"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    slack_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    digest_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    min_severity: Mapped[str] = mapped_column(String(32), nullable=False, default="INFO")
    muted_event_types: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)


class ProjectAutomationSettings(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-project automation policy and threshold controls for n8n workflows."""

    __tablename__ = "project_automation_settings"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_proj_auto_settings_proj"),
        Index("ix_proj_auto_settings_org", "organization_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    automations_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deadline_monitoring_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    deadline_warning_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    risk_escalation_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    risk_escalation_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=70.0)
    scope_change_review_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    approval_reminders_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    approval_reminder_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    document_extraction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    github_sync_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    jira_sync_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reporting_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    report_cadence: Mapped[str] = mapped_column(String(32), nullable=False, default="WEEKLY")
    default_channels: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    max_retry_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    custom_settings: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class NotificationDelivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Atomic delivery reservation & history for multi-channel notifications."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_notif_deliveries_org_idem"
        ),
        Index("ix_notif_deliveries_org_created", "organization_id", "created_at"),
        Index("ix_notif_deliveries_user_channel", "user_id", "channel"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("notifications.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="RESERVED")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    provider_message_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_workflow: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalActivity(UUIDPrimaryKeyMixin, Base):
    """Immutable timeline of reminders, escalations, and actions on approval records."""

    __tablename__ = "approval_activities"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_approval_activities_org_idem"
        ),
        Index("ix_approval_activities_approval_created", "approval_id", "created_at"),
        Index("ix_approval_activities_org_proj", "organization_id", "project_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    approval_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approvals.id", ondelete="CASCADE"),
        nullable=False,
    )
    activity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False, default="AUTOMATION")
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_workflow: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class RiskEscalation(UUIDPrimaryKeyMixin, Base):
    """Audit trail of automated and manual risk escalations."""

    __tablename__ = "risk_escalations"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_risk_escalations_org_idem"
        ),
        Index("ix_risk_escalations_org_proj", "organization_id", "project_id"),
        Index("ix_risk_escalations_risk", "risk_detection_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    risk_detection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("risk_detections.id", ondelete="SET NULL"),
        nullable=True,
    )
    automation_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGH")
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="IN_APP")
    target_roles: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ESCALATED")
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_workflow: Mapped[str | None] = mapped_column(String(160), nullable=True)
    escalated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AutomationRetryAttempt(UUIDPrimaryKeyMixin, Base):
    """Per-attempt retry history for automation events processed by n8n."""

    __tablename__ = "automation_retry_attempts"
    __table_args__ = (
        Index("ix_auto_retry_attempts_event", "automation_event_id", "attempt_number"),
        Index("ix_auto_retry_attempts_org_created", "organization_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    automation_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_events.id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="STARTED")
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    backoff_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    workflow_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AutomationErrorLog(UUIDPrimaryKeyMixin, Base):
    """Centralized, sanitized error reporting for n8n workflows and automation dispatch."""

    __tablename__ = "automation_error_logs"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "dedup_key", name="uq_auto_error_logs_org_dedup"
        ),
        Index("ix_auto_error_logs_org_last_seen", "organization_id", "last_seen_at"),
        Index("ix_auto_error_logs_workflow_resolved", "workflow_name", "is_resolved"),
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    automation_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    workflow_name: Mapped[str] = mapped_column(String(160), nullable=False)
    workflow_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    node_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    error_code: Mapped[str] = mapped_column(
        String(80), nullable=False, default="WORKFLOW_ERROR"
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="ERROR")
    sanitized_message: Mapped[str] = mapped_column(Text, nullable=False)
    context_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    dedup_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
