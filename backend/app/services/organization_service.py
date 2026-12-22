import re
import uuid
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import OrgRole
from app.models.organization import OrganizationMember
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationMemberCreate,
    OrganizationMemberResponse,
    OrganizationMemberRoleUpdate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services.audit_service import AuditService


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"org-{uuid.uuid4().hex[:6]}"


class OrganizationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.org_repo = OrganizationRepository(db)
        self.user_repo = UserRepository(db)
        self.audit_service = AuditService(db)

    def _unique_slug(self, requested_slug: str | None, name: str) -> str:
        if requested_slug:
            if self.org_repo.get_by_slug(requested_slug) is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An organization with this slug already exists.",
                )
            return requested_slug

        base = _slugify(name)[:140]
        candidate = base
        idx = 1
        while self.org_repo.get_by_slug(candidate) is not None:
            candidate = f"{base}-{idx}"
            idx += 1
        return candidate

    def create_organization(self, user: User, payload: OrganizationCreate) -> OrganizationResponse:
        slug = self._unique_slug(payload.slug, payload.name)
        org = self.org_repo.create(name=payload.name, slug=slug)
        self.org_repo.add_member(
            organization_id=org.id,
            user_id=user.id,
            role=OrgRole.OWNER.value,
        )
        self.audit_service.record_event(
            organization_id=org.id,
            actor_type="USER",
            actor_id=user.id,
            action="ORGANIZATION_CREATED",
            entity_type="ORGANIZATION",
            entity_id=org.id,
            metadata={"name": org.name, "slug": org.slug},
        )
        self.db.commit()
        self.db.refresh(org)

        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=OrgRole.OWNER.value,
            member_count=1,
            project_count=0,
            created_at=org.created_at,
            updated_at=org.updated_at,
        )

    def list_user_organizations(self, user: User) -> list[OrganizationResponse]:
        rows = self.org_repo.list_for_user(user.id)
        responses: list[OrganizationResponse] = []
        for org, role in rows:
            responses.append(
                OrganizationResponse(
                    id=org.id,
                    name=org.name,
                    slug=org.slug,
                    role=role,
                    member_count=self.org_repo.count_members(org.id),
                    project_count=self.org_repo.count_projects(org.id),
                    created_at=org.created_at,
                    updated_at=org.updated_at,
                )
            )
        return responses

    def get_organization(self, organization_id: UUID, role: str) -> OrganizationResponse:
        org = self.org_repo.get_by_id(organization_id)
        if org is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=role,
            member_count=self.org_repo.count_members(org.id),
            project_count=self.org_repo.count_projects(org.id),
            created_at=org.created_at,
            updated_at=org.updated_at,
        )

    def update_organization(
        self,
        organization_id: UUID,
        actor: User,
        role: str,
        payload: OrganizationUpdate,
    ) -> OrganizationResponse:
        org = self.org_repo.get_by_id(organization_id)
        if org is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

        changes: dict[str, str] = {}
        if payload.name is not None and payload.name.strip() != org.name:
            changes["previous_name"] = org.name
            org.name = payload.name.strip()
            changes["new_name"] = org.name

        if changes:
            self.audit_service.record_event(
                organization_id=org.id,
                actor_type="USER",
                actor_id=actor.id,
                action="ORGANIZATION_UPDATED",
                entity_type="ORGANIZATION",
                entity_id=org.id,
                metadata=changes,
            )

        self.db.commit()
        self.db.refresh(org)

        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=role,
            member_count=self.org_repo.count_members(org.id),
            project_count=self.org_repo.count_projects(org.id),
            created_at=org.created_at,
            updated_at=org.updated_at,
        )

    def list_members(self, organization_id: UUID) -> list[OrganizationMemberResponse]:
        members = self.org_repo.list_members(organization_id)
        return [
            OrganizationMemberResponse(
                id=m.id,
                organization_id=m.organization_id,
                user_id=m.user_id,
                email=m.user.email,
                full_name=m.user.full_name,
                role=m.role,
                created_at=m.created_at,
            )
            for m in members
        ]

    def add_member(
        self,
        organization_id: UUID,
        actor: User,
        payload: OrganizationMemberCreate,
    ) -> OrganizationMemberResponse:
        target_user = self.user_repo.get_by_email(payload.email)
        if target_user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No registered REQSORA user found with that email address.",
            )

        existing = self.org_repo.get_membership(organization_id, target_user.id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this organization.",
            )

        member = self.org_repo.add_member(
            organization_id=organization_id,
            user_id=target_user.id,
            role=payload.role.value,
        )
        self.audit_service.record_event(
            organization_id=organization_id,
            actor_type="USER",
            actor_id=actor.id,
            action="ORGANIZATION_MEMBER_ADDED",
            entity_type="ORGANIZATION_MEMBER",
            entity_id=member.id,
            metadata={"member_email": target_user.email, "role": payload.role.value},
        )
        self.db.commit()
        self.db.refresh(member)

        return OrganizationMemberResponse(
            id=member.id,
            organization_id=member.organization_id,
            user_id=member.user_id,
            email=target_user.email,
            full_name=target_user.full_name,
            role=member.role,
            created_at=member.created_at,
        )

    def update_member_role(
        self,
        organization_id: UUID,
        member_id: UUID,
        actor: User,
        payload: OrganizationMemberRoleUpdate,
    ) -> OrganizationMemberResponse:
        members = self.org_repo.list_members(organization_id)
        target: OrganizationMember | None = next((m for m in members if m.id == member_id), None)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization member not found.",
            )
        if target.role == OrgRole.OWNER.value and payload.role != OrgRole.OWNER:
            owner_count = sum(1 for m in members if m.role == OrgRole.OWNER.value)
            if owner_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote the last organization owner.",
                )
        prev_role = target.role
        target.role = payload.role.value
        self.audit_service.record_event(
            organization_id=organization_id,
            actor_type="USER",
            actor_id=actor.id,
            action="ORGANIZATION_MEMBER_ROLE_UPDATED",
            entity_type="ORGANIZATION_MEMBER",
            entity_id=target.id,
            metadata={
                "member_email": target.user.email,
                "previous_role": prev_role,
                "new_role": target.role,
            },
        )
        self.db.commit()
        self.db.refresh(target)
        return OrganizationMemberResponse(
            id=target.id,
            organization_id=target.organization_id,
            user_id=target.user_id,
            email=target.user.email,
            full_name=target.user.full_name,
            role=target.role,
            created_at=target.created_at,
        )

    def remove_member(
        self,
        organization_id: UUID,
        member_id: UUID,
        actor: User,
    ) -> None:
        members = self.org_repo.list_members(organization_id)
        target: OrganizationMember | None = next((m for m in members if m.id == member_id), None)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization member not found.",
            )
        if target.role == OrgRole.OWNER.value:
            owner_count = sum(1 for m in members if m.role == OrgRole.OWNER.value)
            if owner_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot remove the last organization owner.",
                )
        email = target.user.email
        self.db.delete(target)
        self.audit_service.record_event(
            organization_id=organization_id,
            actor_type="USER",
            actor_id=actor.id,
            action="ORGANIZATION_MEMBER_REMOVED",
            entity_type="ORGANIZATION_MEMBER",
            entity_id=member_id,
            metadata={"member_email": email},
        )
        self.db.commit()
