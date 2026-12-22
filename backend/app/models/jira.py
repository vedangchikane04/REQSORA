import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class JiraConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Organization-scoped Jira Cloud OAuth 2.0 connection with encrypted tokens."""

    __tablename__ = "jira_connections"
    __table_args__ = (
        UniqueConstraint("organization_id", "cloud_id", name="uq_jira_connections_org_cloud"),
        Index("ix_jira_connections_org_id", "organization_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    cloud_id: Mapped[str] = mapped_column(String(120), nullable=False)
    site_url: Mapped[str] = mapped_column(String(500), nullable=False)
    site_name: Mapped[str] = mapped_column(String(200), nullable=False)
    access_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    scopes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    connected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class JiraProjectMapping(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Maps a Jira Cloud project to a REQSORA project."""

    __tablename__ = "jira_project_mappings"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "jira_connection_id",
            "jira_project_key",
            name="uq_jira_proj_mappings_proj_conn_key",
        ),
        Index("ix_jira_proj_mappings_org_proj", "organization_id", "project_id"),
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
    jira_connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jira_connections.id", ondelete="CASCADE"),
        nullable=False,
    )
    jira_project_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    jira_project_key: Mapped[str] = mapped_column(String(64), nullable=False)
    jira_project_name: Mapped[str] = mapped_column(String(200), nullable=False)
    sync_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True, default="NEVER_SYNCED"
    )
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class JiraIssue(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized Jira Cloud issues synchronized into REQSORA."""

    __tablename__ = "jira_issues"
    __table_args__ = (
        UniqueConstraint("project_id", "issue_key", name="uq_jira_issues_project_key"),
        Index("ix_jira_issues_org_proj", "organization_id", "project_id"),
        Index("ix_jira_issues_status", "project_id", "status"),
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
    jira_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jira_connections.id", ondelete="SET NULL"),
        nullable=True,
    )
    jira_project_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jira_project_mappings.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_issue_id: Mapped[str] = mapped_column(String(64), nullable=False)
    issue_key: Mapped[str] = mapped_column(String(64), nullable=False)
    issue_type: Mapped[str] = mapped_column(String(64), nullable=False, default="Task")
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="To Do")
    status_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    priority: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assignee_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assignee_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    reporter_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    epic_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sprint_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    labels: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    components: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    issue_links: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    comments: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    external_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    external_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    external_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
