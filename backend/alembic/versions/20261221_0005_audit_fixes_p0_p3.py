"""Audit fixes P0-P3: org-scoped idempotency, persistent keys, and extraction ledger

Revision ID: 0005_audit_fixes_p0_p3
Revises: 0004_n8n_integration_infra
Create Date: 2026-12-21 23:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_audit_fixes_p0_p3"
down_revision: Union[str, None] = "0004_n8n_integration_infra"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- 1. Org-scope automation_error_logs dedup_key ---
    op.drop_constraint("uq_auto_error_logs_dedup", "automation_error_logs", type_="unique")
    op.create_unique_constraint(
        "uq_auto_error_logs_org_dedup",
        "automation_error_logs",
        ["organization_id", "dedup_key"],
    )
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_auto_error_logs_global_dedup "
            "ON automation_error_logs (dedup_key) "
            "WHERE organization_id IS NULL AND dedup_key IS NOT NULL"
        )

    # --- 2. Org-scope notification_deliveries idempotency_key ---
    op.drop_constraint(
        "uq_notif_deliveries_idem", "notification_deliveries", type_="unique"
    )
    op.create_unique_constraint(
        "uq_notif_deliveries_org_idem",
        "notification_deliveries",
        ["organization_id", "idempotency_key"],
    )

    # --- 3. Org-scope notifications dedup_key ---
    op.drop_constraint("uq_notifications_user_dedup", "notifications", type_="unique")
    op.create_unique_constraint(
        "uq_notifications_org_user_dedup",
        "notifications",
        ["organization_id", "user_id", "dedup_key"],
    )

    # --- 4. Persistent idempotency_key on risk_history ---
    op.add_column(
        "risk_history", sa.Column("idempotency_key", sa.String(length=200), nullable=True)
    )
    op.create_unique_constraint(
        "uq_risk_history_org_idem",
        "risk_history",
        ["organization_id", "idempotency_key"],
    )

    # --- 5. Persistent idempotency_key on scope_changes ---
    op.add_column(
        "scope_changes", sa.Column("idempotency_key", sa.String(length=200), nullable=True)
    )
    op.create_unique_constraint(
        "uq_scope_changes_org_idem",
        "scope_changes",
        ["organization_id", "idempotency_key"],
    )

    # --- 6. Deduplicate existing project_tasks safely (if any) & add unique constraint ---
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            DELETE FROM project_tasks a
            USING project_tasks b
            WHERE a.id <> b.id
              AND a.project_id = b.project_id
              AND a.external_key IS NOT NULL
              AND a.external_key = b.external_key
              AND (a.updated_at < b.updated_at OR (a.updated_at = b.updated_at AND a.id::text < b.id::text))
            """
        )
    op.create_unique_constraint(
        "uq_project_tasks_proj_ext_key",
        "project_tasks",
        ["project_id", "external_key"],
    )

    # --- 7. Create document_extraction_records persistent idempotency table ---
    op.create_table(
        "document_extraction_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="COMPLETED"),
        sa.Column("chunks_stored", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("suggestions_created", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_workflow", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["document_version_id"], ["document_versions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["document_processing_jobs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_doc_extract_rec_org_idem"
        ),
    )
    op.create_index(
        "ix_doc_extract_rec_doc",
        "document_extraction_records",
        ["document_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_doc_extract_rec_doc", table_name="document_extraction_records")
    op.drop_table("document_extraction_records")

    op.drop_constraint("uq_project_tasks_proj_ext_key", "project_tasks", type_="unique")

    op.drop_constraint("uq_scope_changes_org_idem", "scope_changes", type_="unique")
    op.drop_column("scope_changes", "idempotency_key")

    op.drop_constraint("uq_risk_history_org_idem", "risk_history", type_="unique")
    op.drop_column("risk_history", "idempotency_key")

    op.drop_constraint("uq_notifications_org_user_dedup", "notifications", type_="unique")
    op.create_unique_constraint(
        "uq_notifications_user_dedup", "notifications", ["user_id", "dedup_key"]
    )

    op.drop_constraint(
        "uq_notif_deliveries_org_idem", "notification_deliveries", type_="unique"
    )
    op.create_unique_constraint(
        "uq_notif_deliveries_idem", "notification_deliveries", ["idempotency_key"]
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS uq_auto_error_logs_global_dedup")
    op.drop_constraint("uq_auto_error_logs_org_dedup", "automation_error_logs", type_="unique")
    op.create_unique_constraint(
        "uq_auto_error_logs_dedup", "automation_error_logs", ["dedup_key"]
    )
