"""Add GitHub App installation, repository mapping, CI/review evidence, and webhook tables

Revision ID: 0002_github_integration
Revises: 0001_initial_schema
Create Date: 2026-12-17 23:59:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_github_integration"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONB_VARIANT = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "github_installations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("installation_id", sa.BigInteger(), nullable=False),
        sa.Column("account_login", sa.String(length=200), nullable=False),
        sa.Column("account_type", sa.String(length=32), nullable=False),
        sa.Column("account_avatar_url", sa.String(length=500), nullable=True),
        sa.Column("target_type", sa.String(length=32), nullable=True),
        sa.Column("repository_selection", sa.String(length=32), nullable=False),
        sa.Column("permissions", JSONB_VARIANT, nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("installed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["installed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("installation_id", name="uq_github_installations_installation_id"),
    )
    op.create_index(
        "ix_github_installations_org_id", "github_installations", ["organization_id"], unique=False
    )

    op.create_table(
        "github_repositories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("github_installation_id", sa.Uuid(), nullable=False),
        sa.Column("github_repo_id", sa.BigInteger(), nullable=False),
        sa.Column("owner_login", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("full_name", sa.String(length=350), nullable=False),
        sa.Column("default_branch", sa.String(length=120), nullable=True),
        sa.Column("is_private", sa.Boolean(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("html_url", sa.String(length=500), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=100), nullable=True),
        sa.Column("pushed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["github_installation_id"], ["github_installations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "github_repo_id", name="uq_github_repos_org_repo_id"
        ),
    )
    op.create_index(
        "ix_github_repos_installation_active",
        "github_repositories",
        ["github_installation_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_github_repos_org_full_name",
        "github_repositories",
        ["organization_id", "full_name"],
        unique=False,
    )

    op.create_table(
        "project_repository_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("github_repository_id", sa.Uuid(), nullable=False),
        sa.Column("mapped_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("sync_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["github_repository_id"], ["github_repositories.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["mapped_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id", "github_repository_id", name="uq_project_repo_mappings_project_repo"
        ),
    )
    op.create_index(
        "ix_project_repo_mappings_org_project",
        "project_repository_mappings",
        ["organization_id", "project_id"],
        unique=False,
    )
    op.create_index(
        "ix_project_repo_mappings_repo",
        "project_repository_mappings",
        ["github_repository_id"],
        unique=False,
    )

    op.create_table(
        "github_branches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("github_repository_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("head_sha", sa.String(length=64), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("is_protected", sa.Boolean(), nullable=False),
        sa.Column("last_commit_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["github_repository_id"], ["github_repositories.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id", "github_repository_id", "name", name="uq_github_branches_proj_repo_name"
        ),
    )
    op.create_index(
        "ix_github_branches_org_project",
        "github_branches",
        ["organization_id", "project_id"],
        unique=False,
    )

    op.create_table(
        "pull_request_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("pull_request_id", sa.Uuid(), nullable=False),
        sa.Column("external_review_id", sa.BigInteger(), nullable=False),
        sa.Column("reviewer_handle", sa.String(length=120), nullable=True),
        sa.Column("state", sa.String(length=40), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("html_url", sa.String(length=500), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pull_request_id"], ["pull_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "pull_request_id", "external_review_id", name="uq_pr_reviews_pr_external_id"
        ),
    )
    op.create_index(
        "ix_pr_reviews_org_project",
        "pull_request_reviews",
        ["organization_id", "project_id"],
        unique=False,
    )

    op.create_table(
        "ci_check_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("github_repository_id", sa.Uuid(), nullable=True),
        sa.Column("pull_request_id", sa.Uuid(), nullable=True),
        sa.Column("external_check_id", sa.BigInteger(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("head_sha", sa.String(length=64), nullable=False),
        sa.Column("head_branch", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("conclusion", sa.String(length=40), nullable=True),
        sa.Column("details_url", sa.String(length=500), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["github_repository_id"], ["github_repositories.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pull_request_id"], ["pull_requests.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "github_repository_id",
            "source_type",
            "external_check_id",
            name="uq_ci_check_runs_proj_repo_src_ext",
        ),
    )
    op.create_index(
        "ix_ci_check_runs_org_project", "ci_check_runs", ["organization_id", "project_id"], unique=False
    )
    op.create_index(
        "ix_ci_check_runs_repo_sha", "ci_check_runs", ["github_repository_id", "head_sha"], unique=False
    )

    op.create_table(
        "github_webhook_deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("delivery_id", sa.String(length=128), nullable=False),
        sa.Column("event_name", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=True),
        sa.Column("installation_id", sa.BigInteger(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("github_repository_id", sa.Uuid(), nullable=True),
        sa.Column("signature_verified", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["github_repository_id"], ["github_repositories.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("delivery_id", name="uq_github_webhook_deliveries_delivery_id"),
    )
    op.create_index(
        "ix_github_webhook_deliveries_org_received",
        "github_webhook_deliveries",
        ["organization_id", "received_at"],
        unique=False,
    )

    # Augment existing development_events table
    op.add_column(
        "development_events", sa.Column("github_repository_id", sa.Uuid(), nullable=True)
    )
    op.add_column(
        "development_events", sa.Column("branch_name", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "development_events", sa.Column("html_url", sa.String(length=500), nullable=True)
    )
    op.create_foreign_key(
        "fk_dev_events_github_repo_id",
        "development_events",
        "github_repositories",
        ["github_repository_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_dev_events_proj_occurred", "development_events", ["project_id", "occurred_at"], unique=False
    )
    op.create_unique_constraint(
        "uq_dev_events_project_provider_type_ext",
        "development_events",
        ["project_id", "source_provider", "event_type", "external_id"],
    )

    # Augment existing pull_requests table
    op.add_column("pull_requests", sa.Column("github_repository_id", sa.Uuid(), nullable=True))
    op.add_column("pull_requests", sa.Column("external_pr_id", sa.BigInteger(), nullable=True))
    op.add_column(
        "pull_requests",
        sa.Column("draft", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "pull_requests", sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "pull_requests", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "pull_requests", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_pull_requests_github_repo_id",
        "pull_requests",
        "github_repositories",
        ["github_repository_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_pull_requests_project_repo_num",
        "pull_requests",
        ["project_id", "repository_name", "external_pr_number"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_pull_requests_project_repo_num", "pull_requests", type_="unique")
    op.drop_constraint("fk_pull_requests_github_repo_id", "pull_requests", type_="foreignkey")
    op.drop_column("pull_requests", "last_synced_at")
    op.drop_column("pull_requests", "closed_at")
    op.drop_column("pull_requests", "opened_at")
    op.drop_column("pull_requests", "draft")
    op.drop_column("pull_requests", "external_pr_id")
    op.drop_column("pull_requests", "github_repository_id")

    op.drop_constraint(
        "uq_dev_events_project_provider_type_ext", "development_events", type_="unique"
    )
    op.drop_index("ix_dev_events_proj_occurred", table_name="development_events")
    op.drop_constraint("fk_dev_events_github_repo_id", "development_events", type_="foreignkey")
    op.drop_column("development_events", "html_url")
    op.drop_column("development_events", "branch_name")
    op.drop_column("development_events", "github_repository_id")

    op.drop_index(
        "ix_github_webhook_deliveries_org_received", table_name="github_webhook_deliveries"
    )
    op.drop_table("github_webhook_deliveries")

    op.drop_index("ix_ci_check_runs_repo_sha", table_name="ci_check_runs")
    op.drop_index("ix_ci_check_runs_org_project", table_name="ci_check_runs")
    op.drop_table("ci_check_runs")

    op.drop_index("ix_pr_reviews_org_project", table_name="pull_request_reviews")
    op.drop_table("pull_request_reviews")

    op.drop_index("ix_github_branches_org_project", table_name="github_branches")
    op.drop_table("github_branches")

    op.drop_index("ix_project_repo_mappings_repo", table_name="project_repository_mappings")
    op.drop_index("ix_project_repo_mappings_org_project", table_name="project_repository_mappings")
    op.drop_table("project_repository_mappings")

    op.drop_index("ix_github_repos_org_full_name", table_name="github_repositories")
    op.drop_index("ix_github_repos_installation_active", table_name="github_repositories")
    op.drop_table("github_repositories")

    op.drop_index("ix_github_installations_org_id", table_name="github_installations")
    op.drop_table("github_installations")
