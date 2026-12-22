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


class SlackWorkspace(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Organization-scoped Slack workspace OAuth connection."""

    __tablename__ = "slack_workspaces"
    __table_args__ = (
        UniqueConstraint("team_id", name="uq_slack_workspaces_team_id"),
        Index("ix_slack_workspaces_org_id", "organization_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    team_name: Mapped[str] = mapped_column(String(200), nullable=False)
    bot_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bot_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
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


class SlackChannelMapping(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Maps an authorized Slack channel to a REQSORA project."""

    __tablename__ = "slack_channel_mappings"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "slack_workspace_id", "channel_id", name="uq_slack_map_proj_ws_chan"
        ),
        Index("ix_slack_channel_mappings_org_proj", "organization_id", "project_id"),
        Index("ix_slack_channel_mappings_chan", "channel_id"),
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
    slack_workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("slack_workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel_id: Mapped[str] = mapped_column(String(64), nullable=False)
    channel_name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sync_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_cursor_ts: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True, default="NEVER_SYNCED"
    )
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class SlackMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ingested Slack messages and thread replies stored as supporting project context."""

    __tablename__ = "slack_messages"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "channel_id", "message_ts", name="uq_slack_messages_proj_chan_ts"
        ),
        Index("ix_slack_messages_org_proj", "organization_id", "project_id"),
        Index("ix_slack_messages_posted", "project_id", "posted_at"),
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
    slack_channel_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("slack_channel_mappings.id", ondelete="SET NULL"),
        nullable=True,
    )
    channel_id: Mapped[str] = mapped_column(String(64), nullable=False)
    channel_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    message_ts: Mapped[str] = mapped_column(String(64), nullable=False)
    thread_ts: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_thread_reply: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    user_id_external: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    attachments: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    reactions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    permalink: Mapped[str | None] = mapped_column(String(500), nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
