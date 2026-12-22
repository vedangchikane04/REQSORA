from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_active_org_permission,
    require_project_permission,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import has_permission
from app.repositories.organization_repository import OrganizationRepository
from app.schemas.common import MessageResponse
from app.schemas.github import (
    GitHubCallbackRequest,
    GitHubInstallationResponse,
    GitHubInstallUrlResponse,
    GitHubRepositoryResponse,
    GitHubStatusResponse,
    OrganizationDevelopmentActivityResponse,
    ProjectDevelopmentActivityResponse,
    ProjectGitHubOverviewResponse,
    ProjectGitHubSyncRequest,
    ProjectGitHubSyncResponse,
    ProjectRepoMappingCreateRequest,
    ProjectRepoMappingResponse,
    RepoSyncResult,
)
from app.schemas.integrations import IntegrationSyncLogResponse
from app.services.github_client import GitHubAppClient
from app.services.github_service import GitHubIntegrationService
from app.services.integration_common import list_sync_logs

router = APIRouter(tags=["GitHub Integration"])


def get_github_client() -> GitHubAppClient:
    return GitHubAppClient()


class GitHubCallbackResultResponse(BaseModel):
    installation: GitHubInstallationResponse
    repositories: list[GitHubRepositoryResponse]


class ProjectMappingCreateResponse(BaseModel):
    mapping: ProjectRepoMappingResponse
    sync_result: RepoSyncResult | None = None


@router.get("/integrations/sync-logs", response_model=list[IntegrationSyncLogResponse])
def get_integration_sync_logs(
    provider: str | None = Query(default=None),
    project_id: UUID | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> list[IntegrationSyncLogResponse]:
    rows = list_sync_logs(
        db,
        organization_id=ctx.organization.id,
        project_id=project_id,
        provider=provider,
        limit=limit,
    )
    return [IntegrationSyncLogResponse.model_validate(r) for r in rows]


@router.get("/integrations/github/status", response_model=GitHubStatusResponse)
def get_github_status(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> GitHubStatusResponse:
    return GitHubIntegrationService(db).get_status(ctx.organization.id)


@router.post("/integrations/github/install-url", response_model=GitHubInstallUrlResponse)
def create_github_install_url(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
) -> GitHubInstallUrlResponse:
    return GitHubIntegrationService(db).generate_install_url(
        ctx.organization.id, ctx.user.id
    )


@router.post("/integrations/github/callback", response_model=GitHubCallbackResultResponse)
def complete_github_callback(
    payload: GitHubCallbackRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    gh_client: GitHubAppClient = Depends(get_github_client),
) -> GitHubCallbackResultResponse:
    installation, repositories = GitHubIntegrationService(
        db, client=gh_client
    ).handle_install_callback(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        payload=payload,
    )
    return GitHubCallbackResultResponse(installation=installation, repositories=repositories)


@router.get("/integrations/github/callback")
def redirect_github_callback(
    installation_id: int = Query(..., ge=1),
    state: str = Query(..., min_length=10),
    setup_action: str | None = Query(default=None),
    code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    gh_client: GitHubAppClient = Depends(get_github_client),
) -> RedirectResponse:
    settings = get_settings()
    frontend_base = settings.FRONTEND_APP_URL.rstrip("/")
    service = GitHubIntegrationService(db, client=gh_client)

    try:
        org_id, user_id = service.verify_install_state_token(state)
        membership = OrganizationRepository(db).get_membership(org_id, user_id)
        if membership is None or not has_permission(membership.role, "integration:manage"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User lacks permission to connect GitHub for this organization.",
            )
        service.handle_install_callback(
            organization_id=org_id,
            user_id=user_id,
            payload=GitHubCallbackRequest(
                installation_id=installation_id,
                setup_action=setup_action,
                state=state,
                code=code,
            ),
        )
        qs = urlencode({"github_status": "connected", "installation_id": str(installation_id)})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)
    except HTTPException as exc:
        qs = urlencode({"github_status": "error", "reason": str(exc.detail)})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)


@router.delete("/integrations/github/installation", response_model=MessageResponse)
def disconnect_github_installation(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GitHubIntegrationService(db).disconnect_installation(ctx.organization.id, ctx.user.id)
    return MessageResponse(message="GitHub App installation disconnected.")


@router.get("/integrations/github/repositories", response_model=list[GitHubRepositoryResponse])
def list_github_repositories(
    search: str | None = Query(default=None),
    mapped_filter: str | None = Query(default=None, pattern="^(mapped|unmapped)$"),
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> list[GitHubRepositoryResponse]:
    return GitHubIntegrationService(db).list_repositories(
        ctx.organization.id, search=search, mapped_filter=mapped_filter
    )


@router.post(
    "/integrations/github/repositories/refresh", response_model=list[GitHubRepositoryResponse]
)
def refresh_github_repositories(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    gh_client: GitHubAppClient = Depends(get_github_client),
) -> list[GitHubRepositoryResponse]:
    return GitHubIntegrationService(db, client=gh_client).refresh_repositories(
        ctx.organization.id, ctx.user.id
    )


@router.get(
    "/integrations/github/activity", response_model=OrganizationDevelopmentActivityResponse
)
def get_organization_development_activity(
    event_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> OrganizationDevelopmentActivityResponse:
    return GitHubIntegrationService(db).get_organization_development_activity(
        ctx.organization.id, event_type=event_type, page=page, page_size=page_size
    )


@router.get(
    "/projects/{project_id}/integrations/github",
    response_model=ProjectGitHubOverviewResponse,
)
def get_project_github_overview(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> ProjectGitHubOverviewResponse:
    return GitHubIntegrationService(db).get_project_github_overview(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/projects/{project_id}/integrations/github/mappings",
    response_model=ProjectMappingCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def map_repository_to_project(
    project_id: UUID,
    payload: ProjectRepoMappingCreateRequest,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    gh_client: GitHubAppClient = Depends(get_github_client),
) -> ProjectMappingCreateResponse:
    mapping, sync_result = GitHubIntegrationService(
        db, client=gh_client
    ).map_repository_to_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        github_repository_id=payload.github_repository_id,
        trigger_initial_sync=payload.trigger_initial_sync,
    )
    return ProjectMappingCreateResponse(mapping=mapping, sync_result=sync_result)


@router.delete(
    "/projects/{project_id}/integrations/github/mappings/{mapping_id}",
    response_model=MessageResponse,
)
def unmap_repository_from_project(
    project_id: UUID,
    mapping_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GitHubIntegrationService(db).unmap_repository_from_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        mapping_id=mapping_id,
    )
    return MessageResponse(message="Repository unmapped from project.")


@router.post(
    "/projects/{project_id}/integrations/github/sync",
    response_model=ProjectGitHubSyncResponse,
)
def sync_project_github_repositories(
    project_id: UUID,
    payload: ProjectGitHubSyncRequest | None = None,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    gh_client: GitHubAppClient = Depends(get_github_client),
) -> ProjectGitHubSyncResponse:
    return GitHubIntegrationService(db, client=gh_client).sync_project_repositories(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        github_repository_id=payload.github_repository_id if payload else None,
    )


@router.get(
    "/projects/{project_id}/development-activity",
    response_model=ProjectDevelopmentActivityResponse,
)
def get_project_development_activity(
    project_id: UUID,
    event_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> ProjectDevelopmentActivityResponse:
    return GitHubIntegrationService(db).get_project_development_activity(
        ctx.project.organization_id,
        project_id,
        event_type=event_type,
        page=page,
        page_size=page_size,
    )
