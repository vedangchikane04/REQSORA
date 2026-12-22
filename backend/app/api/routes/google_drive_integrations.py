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
from app.schemas.integrations import (
    DriveFolderMappingCreateRequest,
    DriveFolderMappingResponse,
    DriveSyncResult,
    GoogleDriveConnectionResponse,
    GoogleDriveFolderItem,
    GoogleDriveStatusResponse,
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectDriveOverviewResponse,
)
from app.services.google_drive_client import GoogleDriveClient
from app.services.google_drive_service import GoogleDriveIntegrationService
from app.services.integration_common import verify_oauth_state_token

router = APIRouter(tags=["Google Drive Integration"])


def get_google_drive_client() -> GoogleDriveClient:
    return GoogleDriveClient()


class DriveMappingCreateResponse(BaseModel):
    mapping: DriveFolderMappingResponse
    sync_result: DriveSyncResult | None = None


class DriveSyncRequest(BaseModel):
    mapping_id: UUID | None = None


@router.get("/integrations/google-drive/status", response_model=GoogleDriveStatusResponse)
def get_drive_status(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
) -> GoogleDriveStatusResponse:
    return GoogleDriveIntegrationService(db).get_status(ctx.organization.id)


@router.post("/integrations/google-drive/oauth-url", response_model=OAuthUrlResponse)
def create_drive_oauth_url(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> OAuthUrlResponse:
    return GoogleDriveIntegrationService(db, client=drive_client).generate_oauth_url(
        ctx.organization.id, ctx.user.id
    )


@router.post(
    "/integrations/google-drive/callback", response_model=GoogleDriveConnectionResponse
)
def complete_drive_callback(
    payload: OAuthCallbackRequest,
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> GoogleDriveConnectionResponse:
    return GoogleDriveIntegrationService(db, client=drive_client).handle_oauth_callback(
        organization_id=ctx.organization.id, user_id=ctx.user.id, payload=payload
    )


@router.get("/integrations/google-drive/callback")
def redirect_drive_callback(
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> RedirectResponse:
    settings = get_settings()
    frontend_base = settings.FRONTEND_APP_URL.rstrip("/")
    try:
        org_id, user_id = verify_oauth_state_token(
            state, expected_purpose="google_drive_oauth_state", settings=settings
        )
        membership = OrganizationRepository(db).get_membership(org_id, user_id)
        if membership is None or not has_permission(membership.role, "integration:manage"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User lacks permission to connect Google Drive for this organization.",
            )
        GoogleDriveIntegrationService(db, client=drive_client).handle_oauth_callback(
            organization_id=org_id,
            user_id=user_id,
            payload=OAuthCallbackRequest(code=code, state=state),
        )
        qs = urlencode({"provider": "google-drive", "status": "connected"})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)
    except HTTPException as exc:
        qs = urlencode({"provider": "google-drive", "status": "error", "reason": str(exc.detail)})
        return RedirectResponse(url=f"{frontend_base}/app/integrations?{qs}", status_code=302)


@router.delete("/integrations/google-drive/connection", response_model=MessageResponse)
def disconnect_drive(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:manage")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GoogleDriveIntegrationService(db).disconnect(ctx.organization.id, ctx.user.id)
    return MessageResponse(message="Google Drive disconnected.")


@router.get("/integrations/google-drive/folders", response_model=list[GoogleDriveFolderItem])
def list_drive_folders(
    ctx: OrganizationContext = Depends(require_active_org_permission("integration:read")),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> list[GoogleDriveFolderItem]:
    return GoogleDriveIntegrationService(db, client=drive_client).list_folders(
        ctx.organization.id
    )


@router.get(
    "/projects/{project_id}/integrations/google-drive",
    response_model=ProjectDriveOverviewResponse,
)
def get_project_drive_overview(
    project_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:read")),
    db: Session = Depends(get_db),
) -> ProjectDriveOverviewResponse:
    return GoogleDriveIntegrationService(db).get_project_overview(
        ctx.project.organization_id, project_id
    )


@router.post(
    "/projects/{project_id}/integrations/google-drive/mappings",
    response_model=DriveMappingCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def map_drive_folder(
    project_id: UUID,
    payload: DriveFolderMappingCreateRequest,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> DriveMappingCreateResponse:
    mapping, sync_result = GoogleDriveIntegrationService(
        db, client=drive_client
    ).map_folder(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        payload=payload,
    )
    return DriveMappingCreateResponse(mapping=mapping, sync_result=sync_result)


@router.delete(
    "/projects/{project_id}/integrations/google-drive/mappings/{mapping_id}",
    response_model=MessageResponse,
)
def unmap_drive_folder(
    project_id: UUID,
    mapping_id: UUID,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GoogleDriveIntegrationService(db).unmap_folder(
        ctx.project.organization_id, project_id, mapping_id, ctx.user.id
    )
    return MessageResponse(message="Drive folder mapping removed.")


@router.post(
    "/projects/{project_id}/integrations/google-drive/sync",
    response_model=list[DriveSyncResult],
)
def sync_project_drive(
    project_id: UUID,
    payload: DriveSyncRequest | None = None,
    ctx: ProjectContext = Depends(require_project_permission("integration:sync")),
    db: Session = Depends(get_db),
    drive_client: GoogleDriveClient = Depends(get_google_drive_client),
) -> list[DriveSyncResult]:
    return GoogleDriveIntegrationService(db, client=drive_client).sync_project(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        mapping_id=payload.mapping_id if payload else None,
    )
