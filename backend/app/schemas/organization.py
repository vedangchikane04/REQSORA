from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import OrgRole


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str | None = Field(default=None, min_length=2, max_length=160, pattern=r"^[a-z0-9-]+$")


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    role: str | None = None
    member_count: int | None = None
    project_count: int | None = None
    created_at: datetime
    updated_at: datetime


class OrganizationMemberCreate(BaseModel):
    email: EmailStr
    role: OrgRole = OrgRole.MEMBER


class OrganizationMemberRoleUpdate(BaseModel):
    role: OrgRole


class OrganizationMemberResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime
