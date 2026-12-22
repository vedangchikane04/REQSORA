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
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.integrations import (
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectSlackOverviewResponse,
    SlackChannelMappingCreateRequest,
    SlackChannelMappingResponse,
    SlackMessageResponse,
    SlackRemoteChannel,
    SlackStatusResponse,
    SlackSyncRequest,
    SlackSyncResult,
    SlackWorkspaceResponse,
)
from app.services.integration_common import verify_oauth_state_token
from app.services.slack_client import SlackAPIClient
from app.services.slack_service import SlackIntegrationService

router = APIRouter(tags=["Slack Integration"])


def get_slack_client() -> SlackAPIClient:
    return SlackAPIClient()


class SlackMappingCreateResponse(BaseModel):
    mapping: SlackChannelMappingResponse
    sync_result: SlackSyncResult | None = None


@router.get("/integrations/slack/status", response_model=SlackStatusResponse)
def get_slack_status(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> SlackStatusResponse:
    return SlackIntegrationService(db).get_status(ctx.organization.id)


@router.post("/integrations/slack/oauth-url", response_model=OAuthUrlResponse)
def create_slack_oauth_url(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> OAuthUrlResponse:
    return SlackIntegrationService(db, client=slack_client).generate_oauth_url(
        ctx.organization.id, ctx.user.id
    )


@router.post("/integrations/slack/callback", response_model=SlackWorkspaceResponse)
def complete_slack_callback(
    payload: OAuthCallbackRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> SlackWorkspaceResponse:
    return SlackIntegrationService(db, client=slack_client).handle_oauth_callback(
        organization_id=ctx.organization.id, user_id=ctx.user.id, payload=payload
    )


@router.get("/integrations/slack/callback")
def redirect_slack_callback(
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> RedirectResponse:
    settings = get_settings()
    frontend_base = settings.FRONTEND_APP_URL.rstrip("/")
    try:
        org_id, user_id = verify_oauth_state_token(
            state, expected_purpose="slack_oauth_state", settings=settings
        )
        membership = OrganizationRepository(db).get_membership(org_id, user_id)
        if membership is None or not has_permission(membership.role, "integration:manage"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User lacks permission to connect Slack for this organization.",
            )
        SlackIntegrationService(db, client=slack_client).handle_oauth_callback(
            organization_id=org_id,
            user_id=user_id,
            payload=OAuthCallbackRequest(code=code, state=state),
        )
        qs = urlencode({"provider": "slack", "status": "connected"})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)
    except HTTPException as exc:
        qs = urlencode({"provider": "slack", "status": "error", "reason": str(exc.detail)})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)


@router.delete("/integrations/slack/workspaces/{workspace_id}", response_model=MessageResponse)
def disconnect_slack_workspace(
    workspace_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    SlackIntegrationService(db).disconnect_workspace(
        ctx.organization.id, workspace_id, ctx.user.id
    )
    return MessageResponse(message="Slack workspace disconnected.")


@router.get(
    "/integrations/slack/workspaces/{workspace_id}/channels",
    response_model=list[SlackRemoteChannel],
)
def list_slack_channels(
    workspace_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> list[SlackRemoteChannel]:
    return SlackIntegrationService(db, client=slack_client).discover_channels(
        ctx.organization.id, workspace_id
    )


@router.get("/projects/{project_id}/integrations/slack", response_model=ProjectSlackOverviewResponse)
def get_project_slack_overview(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> ProjectSlackOverviewResponse:
    return SlackIntegrationService(db).get_project_overview(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/projects/{project_id}/integrations/slack/mappings",
    response_model=SlackMappingCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def map_slack_channel(
    project_id: UUID,
    payload: SlackChannelMappingCreateRequest,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> SlackMappingCreateResponse:
    mapping, sync_result = SlackIntegrationService(db, client=slack_client).map_channel(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        payload=payload,
    )
    return SlackMappingCreateResponse(mapping=mapping, sync_result=sync_result)


@router.delete(
    "/projects/{project_id}/integrations/slack/mappings/{mapping_id}",
    response_model=MessageResponse,
)
def unmap_slack_channel(
    project_id: UUID,
    mapping_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    SlackIntegrationService(db).unmap_channel(
        ctx.project.organization_id, project_id, mapping_id, ctx.user.id
    )
    return MessageResponse(message="Slack channel mapping removed.")


@router.post("/projects/{project_id}/integrations/slack/sync", response_model=list[SlackSyncResult])
def sync_project_slack(
    project_id: UUID,
    payload: SlackSyncRequest | None = None,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    slack_client: SlackAPIClient = Depends(get_slack_client),
) -> list[SlackSyncResult]:
    return SlackIntegrationService(db, client=slack_client).sync_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        mapping_id=payload.mapping_id if payload else None,
        incremental=payload.incremental if payload else True,
    )


@router.get(
    "/projects/{project_id}/integrations/slack/messages",
    response_model=PaginatedResponse[SlackMessageResponse],
)
def list_project_slack_messages(
    project_id: UUID,
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SlackMessageResponse]:
    return SlackIntegrationService(db).list_messages(
        ctx.project.organization_id,
        project_id,
        search=search,
        page=page,
        page_size=page_size,
    )
