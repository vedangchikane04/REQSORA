from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.project import ProjectPriority
from app.models.requirement import RequirementApprovalStatus, RequirementStatus


class RequirementCreate(BaseModel):
    requirement_code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=100)
    priority: ProjectPriority = ProjectPriority.MEDIUM
    acceptance_criteria: str | None = Field(default=None, max_length=8000)
    current_status: RequirementStatus = RequirementStatus.NOT_STARTED
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class RequirementUpdate(BaseModel):
    requirement_code: str | None = Field(default=None, min_length=1, max_length=64)
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=100)
    priority: ProjectPriority | None = None
    acceptance_criteria: str | None = Field(default=None, max_length=8000)
    current_status: RequirementStatus | None = None
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    organization_id: UUID
    requirement_code: str
    title: str
    description: str | None
    category: str | None
    priority: str
    acceptance_criteria: str | None
    current_status: str
    confidence_score: float | None
    approval_status: str
    approved_by: UUID | None
    approved_at: datetime | None
    source_type: str
    source_document_id: UUID | None
    created_at: datetime
    updated_at: datetime


class RequirementApprovalDecisionRequest(BaseModel):
    decision_notes: str | None = Field(default=None, max_length=2000)
