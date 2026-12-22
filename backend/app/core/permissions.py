from enum import Enum


class OrgRole(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    PROJECT_MANAGER = "PROJECT_MANAGER"
    MEMBER = "MEMBER"
    VIEWER = "VIEWER"


ALL_READ_PERMISSIONS = {
    "org:read",
    "project:read",
    "requirement:read",
    "integration:read",
    "document:read",
    "intelligence:read",
    "change_request:read",
    "approval:read",
    "automation:read",
    "report:read",
    "audit:read",
}

ROLE_PERMISSIONS: dict[OrgRole, set[str]] = {
    OrgRole.OWNER: {
        *ALL_READ_PERMISSIONS,
        "org:update",
        "org:manage_members",
        "project:create",
        "project:update",
        "project:delete",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "requirement:approve",
        "integration:manage",
        "integration:sync",
        "document:create",
        "document:delete",
        "intelligence:run",
        "intelligence:review",
        "change_request:create",
        "change_request:update",
        "change_request:decide",
        "approval:decide",
        "automation:manage",
        "report:generate",
    },
    OrgRole.ADMIN: {
        *ALL_READ_PERMISSIONS,
        "org:update",
        "org:manage_members",
        "project:create",
        "project:update",
        "project:delete",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "requirement:approve",
        "integration:manage",
        "integration:sync",
        "document:create",
        "document:delete",
        "intelligence:run",
        "intelligence:review",
        "change_request:create",
        "change_request:update",
        "change_request:decide",
        "approval:decide",
        "automation:manage",
        "report:generate",
    },
    OrgRole.PROJECT_MANAGER: {
        *ALL_READ_PERMISSIONS,
        "project:create",
        "project:update",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "requirement:approve",
        "integration:sync",
        "document:create",
        "document:delete",
        "intelligence:run",
        "intelligence:review",
        "change_request:create",
        "change_request:update",
        "change_request:decide",
        "approval:decide",
        "automation:manage",
        "report:generate",
    },
    OrgRole.MEMBER: {
        *ALL_READ_PERMISSIONS,
        "requirement:create",
        "requirement:update",
        "document:create",
        "intelligence:run",
        "change_request:create",
        "change_request:update",
        "report:generate",
    },
    OrgRole.VIEWER: {
        *ALL_READ_PERMISSIONS,
    },
}


def has_permission(role: str | OrgRole, permission: str) -> bool:
    """Return True if the given role grants the requested permission."""
    try:
        org_role = role if isinstance(role, OrgRole) else OrgRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(org_role, set())
