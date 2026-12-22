from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, PaginatedResponse, TimestampedSchema


class OAuthUrlResponse(BaseModel):
    auth_url: str
    state: str
    expires_in_minutes: int = 15


class OAuthCallbackRequest(BaseModel):
    code: str = Field(..., min_length=1)
    state: str = Field(..., min_length=10)


class IntegrationSyncLogResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID | None
    provider: str
    sync_mode: str
    status: str
    items_synced: int
    details: dict[str, Any] | None
    error_message: str | None
    triggered_by_user_id: UUID | None
    started_at: datetime
    completed_at: datetime | None


# --- Jira Schemas ---
class JiraConnectionResponse(TimestampedSchema):
    organization_id: UUID
    cloud_id: str
    site_url: str
    site_name: str
    scopes: str | None
    status: str
    connected_by_user_id: UUID | None
    connected_at: datetime
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_error: str | None


class JiraRemoteProject(BaseModel):
    id: str
    key: str
    name: str
    project_type_key: str | None = None


class JiraStatusResponse(BaseModel):
    configured: bool
    webhook_configured: bool
    connected: bool
    connections: list[JiraConnectionResponse]
    mapped_project_count: int
    issue_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


class JiraProjectMappingCreateRequest(BaseModel):
    jira_connection_id: UUID
    jira_project_key: str = Field(..., min_length=1, max_length=64)
    jira_project_name: str = Field(..., min_length=1, max_length=200)
    jira_project_id: str | None = None
    trigger_initial_sync: bool = True


class JiraProjectMappingResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    jira_connection_id: UUID
    jira_project_id: str | None
    jira_project_key: str
    jira_project_name: str
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None


class JiraIssueResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    jira_connection_id: UUID | None
    jira_project_mapping_id: UUID | None
    external_issue_id: str
    issue_key: str
    issue_type: str
    summary: str
    description: str | None
    status: str
    status_category: str | None
    priority: str | None
    assignee_name: str | None
    assignee_email: str | None
    reporter_name: str | None
    epic_key: str | None
    sprint_name: str | None
    labels: list[str] | None
    components: list[str] | None
    issue_links: list[dict[str, Any]] | None
    comments: list[dict[str, Any]] | None
    external_url: str | None
    external_created_at: datetime | None
    external_updated_at: datetime | None
    last_synced_at: datetime | None


class JiraSyncRequest(BaseModel):
    mapping_id: UUID | None = None
    incremental: bool = True


class JiraSyncResult(BaseModel):
    mapping_id: UUID
    jira_project_key: str
    status: str
    issues_synced: int = 0
    error: str | None = None
    synced_at: datetime


class ProjectJiraOverviewResponse(BaseModel):
    connected: bool
    connections: list[JiraConnectionResponse]
    mappings: list[JiraProjectMappingResponse]
    issue_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


# --- Slack Schemas ---
class SlackWorkspaceResponse(TimestampedSchema):
    organization_id: UUID
    team_id: str
    team_name: str
    bot_user_id: str | None
    scopes: str | None
    status: str
    connected_by_user_id: UUID | None
    connected_at: datetime
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_error: str | None


class SlackRemoteChannel(BaseModel):
    id: str
    name: str
    is_private: bool = False
    is_member: bool = False
    num_members: int | None = None


class SlackStatusResponse(BaseModel):
    configured: bool
    signing_secret_configured: bool
    connected: bool
    workspaces: list[SlackWorkspaceResponse]
    mapped_channel_count: int
    message_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


class SlackChannelMappingCreateRequest(BaseModel):
    slack_workspace_id: UUID
    channel_id: str = Field(..., min_length=1, max_length=64)
    channel_name: str = Field(..., min_length=1, max_length=160)
    is_private: bool = False
    trigger_initial_sync: bool = True


class SlackChannelMappingResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    slack_workspace_id: UUID
    channel_id: str
    channel_name: str
    is_private: bool
    sync_enabled: bool
    last_cursor_ts: str | None
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None


class SlackMessageResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    slack_channel_mapping_id: UUID | None
    channel_id: str
    channel_name: str | None
    message_ts: str
    thread_ts: str | None
    is_thread_reply: bool
    user_id_external: str | None
    user_name: str | None
    text: str
    attachments: list[dict[str, Any]] | None
    reactions: list[dict[str, Any]] | None
    permalink: str | None
    posted_at: datetime


class SlackSyncRequest(BaseModel):
    mapping_id: UUID | None = None
    incremental: bool = True


class SlackSyncResult(BaseModel):
    mapping_id: UUID
    channel_name: str
    status: str
    messages_synced: int = 0
    error: str | None = None
    synced_at: datetime


class ProjectSlackOverviewResponse(BaseModel):
    connected: bool
    workspaces: list[SlackWorkspaceResponse]
    mappings: list[SlackChannelMappingResponse]
    message_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


# --- Google Drive Schemas ---
class GoogleDriveConnectionResponse(TimestampedSchema):
    organization_id: UUID
    google_account_email: str
    scopes: str | None
    status: str
    connected_by_user_id: UUID | None
    connected_at: datetime
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_error: str | None


class GoogleDriveFolderItem(BaseModel):
    id: str
    name: str
    modified_time: datetime | None = None
    web_view_link: str | None = None


class GoogleDriveStatusResponse(BaseModel):
    configured: bool
    connected: bool
    connection: GoogleDriveConnectionResponse | None
    mapped_folder_count: int
    document_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


class DriveFolderMappingCreateRequest(BaseModel):
    drive_folder_id: str = Field(..., min_length=1, max_length=160)
    folder_name: str = Field(..., min_length=1, max_length=255)
    trigger_initial_sync: bool = True


class DriveFolderMappingResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    google_drive_connection_id: UUID
    drive_folder_id: str
    folder_name: str
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None


class DriveSyncResult(BaseModel):
    mapping_id: UUID
    folder_name: str
    status: str
    files_discovered: int = 0
    files_processed: int = 0
    files_skipped_unchanged: int = 0
    files_failed: int = 0
    error: str | None = None
    synced_at: datetime


class ProjectDriveOverviewResponse(BaseModel):
    connected: bool
    connection: GoogleDriveConnectionResponse | None
    mappings: list[DriveFolderMappingResponse]
    document_count: int
    recent_sync_logs: list[IntegrationSyncLogResponse] = Field(default_factory=list)


# --- Unified Overview Health ---
class IntegrationHealthItem(BaseModel):
    provider: str
    configured: bool
    connected: bool
    status: str
    last_synced_at: datetime | None = None
    last_error: str | None = None
    mapped_count: int = 0
