from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, PaginatedResponse, TimestampedSchema


class GitHubInstallUrlResponse(BaseModel):
    install_url: str
    state: str
    expires_in_minutes: int
    app_slug: str


class GitHubCallbackRequest(BaseModel):
    installation_id: int = Field(..., ge=1)
    setup_action: str | None = None
    state: str = Field(..., min_length=10)
    code: str | None = None


class GitHubInstallationResponse(TimestampedSchema):
    organization_id: UUID
    installation_id: int
    account_login: str
    account_type: str
    account_avatar_url: str | None
    target_type: str | None
    repository_selection: str
    permissions: dict[str, Any] | None
    status: str
    installed_by_user_id: UUID | None
    installed_at: datetime
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_error: str | None


class GitHubStatusResponse(BaseModel):
    app_configured: bool
    webhook_configured: bool
    app_slug: str | None
    connected: bool
    installation: GitHubInstallationResponse | None
    repository_count: int
    mapped_project_count: int


class MappedProjectSummary(BaseModel):
    mapping_id: UUID
    project_id: UUID
    project_name: str
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None


class GitHubRepositoryResponse(TimestampedSchema):
    organization_id: UUID
    github_installation_id: UUID
    github_repo_id: int
    owner_login: str
    name: str
    full_name: str
    default_branch: str | None
    is_private: bool
    archived: bool
    html_url: str | None
    description: str | None
    language: str | None
    pushed_at: datetime | None
    is_active: bool
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None
    mapped_projects: list[MappedProjectSummary] = Field(default_factory=list)


class ProjectRepoMappingCreateRequest(BaseModel):
    github_repository_id: UUID
    trigger_initial_sync: bool = True


class ProjectRepoMappingResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    github_repository_id: UUID
    repository_full_name: str
    repository_html_url: str | None
    default_branch: str | None
    is_private: bool
    sync_enabled: bool
    last_synced_at: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None


class ProjectGitHubSyncRequest(BaseModel):
    github_repository_id: UUID | None = None


class RepoSyncResult(BaseModel):
    github_repository_id: UUID
    full_name: str
    status: str
    branches_synced: int = 0
    commits_synced: int = 0
    pull_requests_synced: int = 0
    reviews_synced: int = 0
    check_runs_synced: int = 0
    error: str | None = None
    synced_at: datetime


class ProjectGitHubSyncResponse(BaseModel):
    project_id: UUID
    results: list[RepoSyncResult]


class DevelopmentActivitySummary(BaseModel):
    pull_request_count: int
    open_pr_count: int
    merged_pr_count: int
    commit_count: int
    review_count: int
    check_run_count: int
    branch_count: int
    last_synced_at: datetime | None


class ProjectGitHubOverviewResponse(BaseModel):
    connected: bool
    installation_status: str | None
    mappings: list[ProjectRepoMappingResponse]
    summary: DevelopmentActivitySummary


class PullRequestReviewResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    pull_request_id: UUID
    external_review_id: int
    reviewer_handle: str | None
    state: str
    body: str | None
    commit_sha: str | None
    html_url: str | None
    submitted_at: datetime | None


class CICheckRunResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    github_repository_id: UUID | None
    pull_request_id: UUID | None
    external_check_id: int
    source_type: str
    name: str
    head_sha: str
    head_branch: str | None
    status: str
    conclusion: str | None
    details_url: str | None
    started_at: datetime | None
    completed_at: datetime | None


class PullRequestResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    github_repository_id: UUID | None
    external_pr_id: int | None
    external_pr_number: int
    repository_name: str
    title: str
    author_handle: str | None
    status: str
    draft: bool
    base_branch: str | None
    head_branch: str | None
    opened_at: datetime | None
    closed_at: datetime | None
    merged_at: datetime | None
    last_synced_at: datetime | None
    url: str | None
    review_count: int = 0
    latest_review_state: str | None = None
    ci_status: str | None = None
    reviews: list[PullRequestReviewResponse] = Field(default_factory=list)


class GitHubBranchResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    github_repository_id: UUID
    name: str
    head_sha: str | None
    is_default: bool
    is_protected: bool
    last_commit_at: datetime | None


class DevelopmentEventResponse(OrmBaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    github_repository_id: UUID | None
    source_provider: str
    event_type: str
    external_id: str | None
    author_identifier: str | None
    branch_name: str | None
    html_url: str | None
    title: str
    payload: dict[str, Any] | None
    occurred_at: datetime
    created_at: datetime


class ProjectDevelopmentActivityResponse(BaseModel):
    summary: DevelopmentActivitySummary
    pull_requests: list[PullRequestResponse]
    branches: list[GitHubBranchResponse]
    check_runs: list[CICheckRunResponse]
    events: PaginatedResponse[DevelopmentEventResponse]


class OrganizationDevelopmentActivityResponse(BaseModel):
    summary: DevelopmentActivitySummary
    pull_requests: list[PullRequestResponse]
    check_runs: list[CICheckRunResponse]
    events: PaginatedResponse[DevelopmentEventResponse]


class WebhookProcessResponse(BaseModel):
    status: str
    delivery_id: str
    event_name: str
    processed: bool
    message: str
