from enum import Enum


class OrgRole(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    PROJECT_MANAGER = "PROJECT_MANAGER"
    MEMBER = "MEMBER"
    VIEWER = "VIEWER"


# Role privilege hierarchy and explicit capability sets
ROLE_PERMISSIONS: dict[OrgRole, set[str]] = {
    OrgRole.OWNER: {
        "org:read",
        "org:update",
        "org:manage_members",
        "project:read",
        "project:create",
        "project:update",
        "project:delete",
        "requirement:read",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "audit:read",
    },
    OrgRole.ADMIN: {
        "org:read",
        "org:update",
        "org:manage_members",
        "project:read",
        "project:create",
        "project:update",
        "project:delete",
        "requirement:read",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "audit:read",
    },
    OrgRole.PROJECT_MANAGER: {
        "org:read",
        "project:read",
        "project:create",
        "project:update",
        "requirement:read",
        "requirement:create",
        "requirement:update",
        "requirement:delete",
        "audit:read",
    },
    OrgRole.MEMBER: {
        "org:read",
        "project:read",
        "requirement:read",
        "requirement:create",
        "requirement:update",
        "audit:read",
    },
    OrgRole.VIEWER: {
        "org:read",
        "project:read",
        "requirement:read",
        "audit:read",
    },
}


def has_permission(role: str | OrgRole, permission: str) -> bool:
    """Return True if the given role grants the requested permission."""
    try:
        org_role = role if isinstance(role, OrgRole) else OrgRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(org_role, set())
