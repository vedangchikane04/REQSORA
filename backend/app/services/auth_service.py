import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.core.permissions import OrgRole
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AuthResponse,
    CurrentUserResponse,
    LoginRequest,
    OrganizationMembershipSummary,
    RegisterRequest,
    UserProfileUpdateRequest,
    UserResponse,
)
from app.services.audit_service import AuditService


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"org-{uuid.uuid4().hex[:6]}"


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.org_repo = OrganizationRepository(db)
        self.audit_service = AuditService(db)
        self.settings = get_settings()

    def _build_membership_summaries(self, user_id: uuid.UUID) -> list[OrganizationMembershipSummary]:
        rows = self.org_repo.list_for_user(user_id)
        return [
            OrganizationMembershipSummary(
                organization_id=org.id,
                organization_name=org.name,
                organization_slug=org.slug,
                role=role,
            )
            for org, role in rows
        ]

    def _generate_unique_slug(self, base_name: str) -> str:
        base_slug = _slugify(base_name)[:140]
        candidate = base_slug
        counter = 1
        while self.org_repo.get_by_slug(candidate) is not None:
            candidate = f"{base_slug}-{counter}"
            counter += 1
        return candidate

    def register(self, payload: RegisterRequest) -> AuthResponse:
        existing = self.user_repo.get_by_email(payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

        password_hash = hash_password(payload.password)
        user = self.user_repo.create(
            email=payload.email,
            password_hash=password_hash,
            full_name=payload.full_name,
        )

        # Create an initial organization if requested (or default workspace from full_name)
        org_name = (
            payload.organization_name.strip()
            if payload.organization_name and payload.organization_name.strip()
            else f"{payload.full_name.strip()}'s Workspace"
        )
        slug = self._generate_unique_slug(org_name)
        organization = self.org_repo.create(name=org_name, slug=slug)
        self.org_repo.add_member(
            organization_id=organization.id,
            user_id=user.id,
            role=OrgRole.OWNER.value,
        )

        self.audit_service.record_event(
            organization_id=organization.id,
            actor_type="USER",
            actor_id=user.id,
            action="USER_REGISTERED",
            entity_type="USER",
            entity_id=user.id,
            metadata={"email": user.email},
        )
        self.audit_service.record_event(
            organization_id=organization.id,
            actor_type="USER",
            actor_id=user.id,
            action="ORGANIZATION_CREATED",
            entity_type="ORGANIZATION",
            entity_id=organization.id,
            metadata={"name": organization.name, "slug": organization.slug},
        )

        self.db.commit()
        self.db.refresh(user)
        logger.info("Registered user %s with organization %s", user.id, organization.id)

        token = create_access_token(subject=user.id)
        return AuthResponse(
            access_token=token,
            expires_in_minutes=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            user=UserResponse.model_validate(user),
            organizations=self._build_membership_summaries(user.id),
        )

    def login(self, payload: LoginRequest) -> AuthResponse:
        user = self.user_repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            logger.warning("Failed login attempt for email=%s", payload.email.lower())
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        memberships = self._build_membership_summaries(user.id)
        primary_org_id = memberships[0].organization_id if memberships else None

        self.audit_service.record_event(
            organization_id=primary_org_id,
            actor_type="USER",
            actor_id=user.id,
            action="USER_LOGGED_IN",
            entity_type="USER",
            entity_id=user.id,
            metadata={"email": user.email},
        )
        self.db.commit()

        token = create_access_token(subject=user.id)
        return AuthResponse(
            access_token=token,
            expires_in_minutes=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            user=UserResponse.model_validate(user),
            organizations=memberships,
        )

    def logout(self, user: User, organization_id: uuid.UUID | None = None) -> None:
        memberships = self._build_membership_summaries(user.id)
        org_id = organization_id
        if org_id is not None:
            valid_org_ids = {m.organization_id for m in memberships}
            if org_id not in valid_org_ids:
                org_id = None
        if org_id is None and memberships:
            org_id = memberships[0].organization_id

        self.audit_service.record_event(
            organization_id=org_id,
            actor_type="USER",
            actor_id=user.id,
            action="USER_LOGGED_OUT",
            entity_type="USER",
            entity_id=user.id,
        )
        self.db.commit()

    def get_current_user_details(self, user: User) -> CurrentUserResponse:
        return CurrentUserResponse(
            user=UserResponse.model_validate(user),
            organizations=self._build_membership_summaries(user.id),
        )

    def update_profile(
        self, user: User, payload: UserProfileUpdateRequest
    ) -> CurrentUserResponse:
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()

        if payload.new_password is not None:
            if not payload.current_password or not verify_password(
                payload.current_password, user.password_hash
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Current password is required and must be valid to change password.",
                )
            user.password_hash = hash_password(payload.new_password)

        self.db.commit()
        self.db.refresh(user)
        return self.get_current_user_details(user)
