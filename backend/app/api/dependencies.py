import hmac
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import has_permission
from app.core.security import decode_access_token
from app.models.organization import Organization, OrganizationMember
from app.models.project import Project
from app.models.requirement import ProjectRequirement
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.requirement_repository import RequirementRepository
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class OrganizationContext:
    user: User
    organization: Organization
    membership: OrganizationMember


@dataclass
class ProjectContext:
    user: User
    project: Project
    membership: OrganizationMember


@dataclass
class RequirementContext:
    user: User
    requirement: ProjectRequirement
    membership: OrganizationMember


@dataclass
class N8nServiceContext:
    """Authenticated n8n service-to-service caller context."""

    service_name: str
    workflow_name: str | None = None
    execution_id: str | None = None
    correlation_id: str | None = None


def require_n8n_service_auth(
    x_reqsora_service_key: str | None = Header(default=None, alias="X-Reqsora-Service-Key"),
    x_n8n_workflow: str | None = Header(default=None, alias="X-N8N-Workflow"),
    x_n8n_execution_id: str | None = Header(default=None, alias="X-N8N-Execution-ID"),
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> N8nServiceContext:
    """Validate inbound service-to-service API key for n8n -> REQSORA calls.

    Strictly separate from user JWTs and outbound n8n webhook credentials.
    """
    settings = get_settings()
    expected = (settings.N8N_INBOUND_SERVICE_KEY or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="N8N_INBOUND_SERVICE_KEY is not configured on the server.",
        )
    if not x_reqsora_service_key or not hmac.compare_digest(
        expected, x_reqsora_service_key.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing service authentication key.",
        )
    return N8nServiceContext(
        service_name="n8n",
        workflow_name=(x_n8n_workflow or "").strip()[:160] or None,
        execution_id=(x_n8n_execution_id or "").strip()[:160] or None,
        correlation_id=(x_correlation_id or "").strip()[:160] or None,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
        sub = payload.get("sub")
        if not sub:
            raise ValueError("Missing subject")
        user_id = UUID(sub)
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _parse_optional_org_header(x_organization_id: str | None) -> UUID | None:
    if x_organization_id is None or not x_organization_id.strip():
        return None
    try:
        return UUID(x_organization_id.strip())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid X-Organization-ID header format.",
        )


def resolve_org_context(
    organization_id: UUID | None = Query(default=None),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationContext:
    header_org_id = _parse_optional_org_header(x_organization_id)
    if organization_id and header_org_id and organization_id != header_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conflicting organization_id query parameter and X-Organization-ID header.",
        )

    target_org_id = organization_id or header_org_id
    org_repo = OrganizationRepository(db)

    if target_org_id is None:
        memberships = org_repo.list_for_user(current_user.id)
        if not memberships:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User does not belong to any organization.",
            )
        target_org_id = memberships[0][0].id

    org = org_repo.get_by_id(target_org_id)
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )

    membership = org_repo.get_membership(target_org_id, current_user.id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this organization.",
        )

    return OrganizationContext(user=current_user, organization=org, membership=membership)


def require_org_permission(permission: str):
    def _dependency(
        organization_id: UUID,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> OrganizationContext:
        org_repo = OrganizationRepository(db)
        org = org_repo.get_by_id(organization_id)
        if org is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found.",
            )
        membership = org_repo.get_membership(organization_id, current_user.id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this organization.",
            )
        if not has_permission(membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{membership.role}' lacks permission '{permission}'.",
            )
        return OrganizationContext(user=current_user, organization=org, membership=membership)

    return _dependency


def require_active_org_permission(permission: str):
    def _dependency(
        ctx: OrganizationContext = Depends(resolve_org_context),
    ) -> OrganizationContext:
        if not has_permission(ctx.membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.membership.role}' lacks permission '{permission}'.",
            )
        return ctx

    return _dependency


def require_project_permission(permission: str):
    def _dependency(
        project_id: UUID,
        x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> ProjectContext:
        project = ProjectRepository(db).get_by_id(project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        header_org_id = _parse_optional_org_header(x_organization_id)
        if header_org_id is not None and header_org_id != project.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Project does not belong to the active organization.",
            )

        membership = OrganizationRepository(db).get_membership(
            project.organization_id, current_user.id
        )
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this project's organization.",
            )
        if not has_permission(membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{membership.role}' lacks permission '{permission}'.",
            )
        return ProjectContext(user=current_user, project=project, membership=membership)

    return _dependency


def require_requirement_permission(permission: str):
    def _dependency(
        requirement_id: UUID,
        x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> RequirementContext:
        requirement = RequirementRepository(db).get_by_id(requirement_id)
        if requirement is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requirement not found.",
            )

        header_org_id = _parse_optional_org_header(x_organization_id)
        if header_org_id is not None and header_org_id != requirement.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Requirement does not belong to the active organization.",
            )

        membership = OrganizationRepository(db).get_membership(
            requirement.organization_id, current_user.id
        )
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this requirement's organization.",
            )
        if not has_permission(membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{membership.role}' lacks permission '{permission}'.",
            )
        return RequirementContext(
            user=current_user, requirement=requirement, membership=membership
        )

    return _dependency
