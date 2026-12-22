"""Add n8n automation integration infrastructure

Revision ID: 0004_n8n_integration_infra
Revises: 0003_full_platform
Create Date: 2026-12-21 22:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_n8n_integration_infra"
down_revision: Union[str, None] = "0003_full_platform"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

jsonb_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    # --- 1. Extend automation_events (additive, preserves existing rows) ---
    op.add_column("automation_events", sa.Column("idempotency_key", sa.String(length=200), nullable=True))
    op.add_column("automation_events", sa.Column("source_workflow", sa.String(length=160), nullable=True))
    op.add_column("automation_events", sa.Column("correlation_id", sa.String(length=160), nullable=True))
    op.add_column(
        "automation_events",
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
    )
    op.add_column("automation_events", sa.Column("locked_by", sa.String(length=160), nullable=True))
    op.add_column("automation_events", sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "automation_events",
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "automation_events",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "automation_events",
        sa.Column("dead_lettered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("automation_events", sa.Column("last_error_code", sa.String(length=80), nullable=True))
    op.add_column(
        "automation_events",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_unique_constraint(
        "uq_automation_events_org_idem",
        "automation_events",
        ["organization_id", "idempotency_key"],
    )
    op.create_index(
        "ix_automation_events_retry_due",
        "automation_events",
        ["status", "next_retry_at"],
        unique=False,
    )

    # --- 2. Extend notification_preferences ---
    op.add_column(
        "notification_preferences",
        sa.Column("slack_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "notification_preferences",
        sa.Column("digest_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "notification_preferences",
        sa.Column("min_severity", sa.String(length=32), nullable=False, server_default="INFO"),
    )

    # --- 3. Extend generated_reports ---
    op.add_column("generated_reports", sa.Column("idempotency_key", sa.String(length=200), nullable=True))
    op.add_column("generated_reports", sa.Column("storage_backend", sa.String(length=32), nullable=True))
    op.add_column("generated_reports", sa.Column("storage_path", sa.String(length=500), nullable=True))
    op.add_column(
        "generated_reports",
        sa.Column("content_format", sa.String(length=32), nullable=False, server_default="JSON"),
    )
    op.add_column("generated_reports", sa.Column("source_workflow", sa.String(length=160), nullable=True))
    op.create_unique_constraint(
        "uq_generated_reports_org_idem",
        "generated_reports",
        ["organization_id", "idempotency_key"],
    )

    # --- 4. Create project_automation_settings ---
    op.create_table(
        "project_automation_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("automations_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "deadline_monitoring_enabled", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("deadline_warning_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("risk_escalation_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("risk_escalation_threshold", sa.Float(), nullable=False, server_default="70.0"),
        sa.Column(
            "scope_change_review_enabled", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "approval_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("approval_reminder_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column(
            "document_extraction_enabled", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("github_sync_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("jira_sync_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reporting_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("report_cadence", sa.String(length=32), nullable=False, server_default="WEEKLY"),
        sa.Column("default_channels", jsonb_type, nullable=True),
        sa.Column("max_retry_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("custom_settings", jsonb_type, nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_proj_auto_settings_proj"),
    )
    op.create_index(
        "ix_proj_auto_settings_org", "project_automation_settings", ["organization_id"], unique=False
    )

    # --- 5. Create notification_deliveries ---
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("notification_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="RESERVED"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("provider_message_id", sa.String(length=200), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("source_workflow", sa.String(length=160), nullable=True),
        sa.Column("metadata_json", jsonb_type, nullable=True),
        sa.Column("reserved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_notif_deliveries_idem"),
    )
    op.create_index(
        "ix_notif_deliveries_org_created",
        "notification_deliveries",
        ["organization_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_notif_deliveries_user_channel",
        "notification_deliveries",
        ["user_id", "channel"],
        unique=False,
    )

    # --- 6. Create approval_activities ---
    op.create_table(
        "approval_activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("actor_type", sa.String(length=32), nullable=False, server_default="AUTOMATION"),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("details_json", jsonb_type, nullable=True),
        sa.Column("idempotency_key", sa.String(length=200), nullable=True),
        sa.Column("source_workflow", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approval_id"], ["approvals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_approval_activities_org_idem"
        ),
    )
    op.create_index(
        "ix_approval_activities_approval_created",
        "approval_activities",
        ["approval_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_approval_activities_org_proj",
        "approval_activities",
        ["organization_id", "project_id"],
        unique=False,
    )

    # --- 7. Create risk_escalations ---
    op.create_table(
        "risk_escalations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("risk_detection_id", sa.Uuid(), nullable=True),
        sa.Column("automation_event_id", sa.Uuid(), nullable=True),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="HIGH"),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="IN_APP"),
        sa.Column("target_roles", jsonb_type, nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ESCALATED"),
        sa.Column("idempotency_key", sa.String(length=200), nullable=True),
        sa.Column("source_workflow", sa.String(length=160), nullable=True),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_by", sa.Uuid(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["acknowledged_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["automation_event_id"], ["automation_events.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["risk_detection_id"], ["risk_detections.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_risk_escalations_org_idem"
        ),
    )
    op.create_index(
        "ix_risk_escalations_org_proj",
        "risk_escalations",
        ["organization_id", "project_id"],
        unique=False,
    )
    op.create_index(
        "ix_risk_escalations_risk", "risk_escalations", ["risk_detection_id"], unique=False
    )

    # --- 8. Create automation_retry_attempts ---
    op.create_table(
        "automation_retry_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("automation_event_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="STARTED"),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("backoff_seconds", sa.Integer(), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("workflow_name", sa.String(length=160), nullable=True),
        sa.Column("execution_id", sa.String(length=160), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["automation_event_id"], ["automation_events.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_auto_retry_attempts_event",
        "automation_retry_attempts",
        ["automation_event_id", "attempt_number"],
        unique=False,
    )
    op.create_index(
        "ix_auto_retry_attempts_org_created",
        "automation_retry_attempts",
        ["organization_id", "created_at"],
        unique=False,
    )

    # --- 9. Create automation_error_logs ---
    op.create_table(
        "automation_error_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("automation_event_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_name", sa.String(length=160), nullable=False),
        sa.Column("workflow_id", sa.String(length=120), nullable=True),
        sa.Column("node_name", sa.String(length=160), nullable=True),
        sa.Column("execution_id", sa.String(length=160), nullable=True),
        sa.Column(
            "error_code", sa.String(length=80), nullable=False, server_default="WORKFLOW_ERROR"
        ),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="ERROR"),
        sa.Column("sanitized_message", sa.Text(), nullable=False),
        sa.Column("context_json", jsonb_type, nullable=True),
        sa.Column("dedup_key", sa.String(length=200), nullable=True),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["automation_event_id"], ["automation_events.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedup_key", name="uq_auto_error_logs_dedup"),
    )
    op.create_index(
        "ix_auto_error_logs_org_last_seen",
        "automation_error_logs",
        ["organization_id", "last_seen_at"],
        unique=False,
    )
    op.create_index(
        "ix_auto_error_logs_workflow_resolved",
        "automation_error_logs",
        ["workflow_name", "is_resolved"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_auto_error_logs_workflow_resolved", table_name="automation_error_logs")
    op.drop_index("ix_auto_error_logs_org_last_seen", table_name="automation_error_logs")
    op.drop_table("automation_error_logs")

    op.drop_index("ix_auto_retry_attempts_org_created", table_name="automation_retry_attempts")
    op.drop_index("ix_auto_retry_attempts_event", table_name="automation_retry_attempts")
    op.drop_table("automation_retry_attempts")

    op.drop_index("ix_risk_escalations_risk", table_name="risk_escalations")
    op.drop_index("ix_risk_escalations_org_proj", table_name="risk_escalations")
    op.drop_table("risk_escalations")

    op.drop_index("ix_approval_activities_org_proj", table_name="approval_activities")
    op.drop_index("ix_approval_activities_approval_created", table_name="approval_activities")
    op.drop_table("approval_activities")

    op.drop_index("ix_notif_deliveries_user_channel", table_name="notification_deliveries")
    op.drop_index("ix_notif_deliveries_org_created", table_name="notification_deliveries")
    op.drop_table("notification_deliveries")

    op.drop_index("ix_proj_auto_settings_org", table_name="project_automation_settings")
    op.drop_table("project_automation_settings")

    op.drop_constraint("uq_generated_reports_org_idem", "generated_reports", type_="unique")
    op.drop_column("generated_reports", "source_workflow")
    op.drop_column("generated_reports", "content_format")
    op.drop_column("generated_reports", "storage_path")
    op.drop_column("generated_reports", "storage_backend")
    op.drop_column("generated_reports", "idempotency_key")

    op.drop_column("notification_preferences", "min_severity")
    op.drop_column("notification_preferences", "digest_enabled")
    op.drop_column("notification_preferences", "slack_enabled")

    op.drop_index("ix_automation_events_retry_due", table_name="automation_events")
    op.drop_constraint("uq_automation_events_org_idem", "automation_events", type_="unique")
    op.drop_column("automation_events", "updated_at")
    op.drop_column("automation_events", "last_error_code")
    op.drop_column("automation_events", "dead_lettered_at")
    op.drop_column("automation_events", "completed_at")
    op.drop_column("automation_events", "lease_expires_at")
    op.drop_column("automation_events", "locked_at")
    op.drop_column("automation_events", "locked_by")
    op.drop_column("automation_events", "max_attempts")
    op.drop_column("automation_events", "correlation_id")
    op.drop_column("automation_events", "source_workflow")
    op.drop_column("automation_events", "idempotency_key")
