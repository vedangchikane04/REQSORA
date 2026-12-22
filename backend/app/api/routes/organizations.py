from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import OrganizationContext, get_current_user, require_org_permission
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationMemberCreate,
    OrganizationMemberResponse,
    OrganizationMemberRoleUpdate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services.organization_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return OrganizationService(db).create_organization(current_user, payload)


@router.get("", response_model=list[OrganizationResponse])
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    return OrganizationService(db).list_user_organizations(current_user)


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: UUID,
    ctx: OrganizationContext = Depends(require_org_permission("org:read")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return OrganizationService(db).get_organization(organization_id, ctx.membership.role)


@router.patch("/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    organization_id: UUID,
    payload: OrganizationUpdate,
    ctx: OrganizationContext = Depends(require_org_permission("org:update")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return OrganizationService(db).update_organization(
        organization_id, ctx.user, ctx.membership.role, payload
    )


@router.get("/{organization_id}/members", response_model=list[OrganizationMemberResponse])
def list_organization_members(
    organization_id: UUID,
    _: OrganizationContext = Depends(require_org_permission("org:read")),
    db: Session = Depends(get_db),
) -> list[OrganizationMemberResponse]:
    return OrganizationService(db).list_members(organization_id)


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_organization_member(
    organization_id: UUID,
    payload: OrganizationMemberCreate,
    ctx: OrganizationContext = Depends(require_org_permission("org:manage_members")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    return OrganizationService(db).add_member(organization_id, ctx.user, payload)


@router.patch(
    "/{organization_id}/members/{member_id}",
    response_model=OrganizationMemberResponse,
)
def update_organization_member_role(
    organization_id: UUID,
    member_id: UUID,
    payload: OrganizationMemberRoleUpdate,
    ctx: OrganizationContext = Depends(require_org_permission("org:manage_members")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    return OrganizationService(db).update_member_role(
        organization_id, member_id, ctx.user, payload
    )


@router.delete(
    "/{organization_id}/members/{member_id}",
    response_model=MessageResponse,
)
def remove_organization_member(
    organization_id: UUID,
    member_id: UUID,
    ctx: OrganizationContext = Depends(require_org_permission("org:manage_members")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    OrganizationService(db).remove_member(organization_id, member_id, ctx.user)
    return MessageResponse(message="Organization member removed.")
