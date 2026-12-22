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
    JiraConnectionResponse,
    JiraIssueResponse,
    JiraProjectMappingCreateRequest,
    JiraProjectMappingResponse,
    JiraRemoteProject,
    JiraStatusResponse,
    JiraSyncRequest,
    JiraSyncResult,
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectJiraOverviewResponse,
)
from app.services.integration_common import verify_oauth_state_token
from app.services.jira_client import JiraCloudClient
from app.services.jira_service import JiraIntegrationService

router = APIRouter(tags=["Jira Integration"])


def get_jira_client() -> JiraCloudClient:
    return JiraCloudClient()


class JiraMappingCreateResponse(BaseModel):
    mapping: JiraProjectMappingResponse
    sync_result: JiraSyncResult | None = None


@router.get("/integrations/jira/status", response_model=JiraStatusResponse)
def get_jira_status(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> JiraStatusResponse:
    return JiraIntegrationService(db).get_status(ctx.organization.id)


@router.post("/integrations/jira/oauth-url", response_model=OAuthUrlResponse)
def create_jira_oauth_url(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> OAuthUrlResponse:
    return JiraIntegrationService(db, client=jira_client).generate_oauth_url(
        ctx.organization.id, ctx.user.id
    )


@router.post("/integrations/jira/callback", response_model=list[JiraConnectionResponse])
def complete_jira_callback(
    payload: OAuthCallbackRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> list[JiraConnectionResponse]:
    return JiraIntegrationService(db, client=jira_client).handle_oauth_callback(
        organization_id=ctx.organization.id, user_id=ctx.user.id, payload=payload
    )


@router.get("/integrations/jira/callback")
def redirect_jira_callback(
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> RedirectResponse:
    settings = get_settings()
    frontend_base = settings.FRONTEND_APP_URL.rstrip("/")
    try:
        org_id, user_id = verify_oauth_state_token(
            state, expected_purpose="jira_oauth_state", settings=settings
        )
        membership = OrganizationRepository(db).get_membership(org_id, user_id)
        if membership is None or not has_permission(membership.role, "integration:manage"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User lacks permission to connect Jira for this organization.",
            )
        JiraIntegrationService(db, client=jira_client).handle_oauth_callback(
            organization_id=org_id,
            user_id=user_id,
            payload=OAuthCallbackRequest(code=code, state=state),
        )
        qs = urlencode({"provider": "jira", "status": "connected"})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)
    except HTTPException as exc:
        qs = urlencode({"provider": "jira", "status": "error", "reason": str(exc.detail)})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)


@router.delete("/integrations/jira/connections/{connection_id}", response_model=MessageResponse)
def disconnect_jira_connection(
    connection_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    JiraIntegrationService(db).disconnect_connection(
        ctx.organization.id, connection_id, ctx.user.id
    )
    return MessageResponse(message="Jira connection removed.")


@router.get(
    "/integrations/jira/connections/{connection_id}/projects",
    response_model=list[JiraRemoteProject],
)
def list_jira_remote_projects(
    connection_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> list[JiraRemoteProject]:
    return JiraIntegrationService(db, client=jira_client).discover_projects(
        ctx.organization.id, connection_id
    )


@router.get("/projects/{project_id}/integrations/jira", response_model=ProjectJiraOverviewResponse)
def get_project_jira_overview(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> ProjectJiraOverviewResponse:
    return JiraIntegrationService(db).get_project_overview(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/projects/{project_id}/integrations/jira/mappings",
    response_model=JiraMappingCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def map_jira_project(
    project_id: UUID,
    payload: JiraProjectMappingCreateRequest,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> JiraMappingCreateResponse:
    mapping, sync_result = JiraIntegrationService(db, client=jira_client).map_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        payload=payload,
    )
    return JiraMappingCreateResponse(mapping=mapping, sync_result=sync_result)


@router.delete(
    "/projects/{project_id}/integrations/jira/mappings/{mapping_id}",
    response_model=MessageResponse,
)
def unmap_jira_project(
    project_id: UUID,
    mapping_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    JiraIntegrationService(db).unmap_project(
        ctx.project.organization_id, project_id, mapping_id, ctx.user.id
    )
    return MessageResponse(message="Jira project mapping removed.")


@router.post("/projects/{project_id}/integrations/jira/sync", response_model=list[JiraSyncResult])
def sync_project_jira(
    project_id: UUID,
    payload: JiraSyncRequest | None = None,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    jira_client: JiraCloudClient = Depends(get_jira_client),
) -> list[JiraSyncResult]:
    return JiraIntegrationService(db, client=jira_client).sync_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        mapping_id=payload.mapping_id if payload else None,
        incremental=payload.incremental if payload else True,
    )


@router.get(
    "/projects/{project_id}/integrations/jira/issues",
    response_model=PaginatedResponse[JiraIssueResponse],
)
def list_project_jira_issues(
    project_id: UUID,
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    issue_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[JiraIssueResponse]:
    return JiraIntegrationService(db).list_issues(
        ctx.project.organization_id,
        project_id,
        search=search,
        status_filter=status_filter,
        issue_type=issue_type,
        page=page,
        page_size=page_size,
    )
