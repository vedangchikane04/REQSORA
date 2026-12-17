import uuid
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.project import Project


class RequirementStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    EVIDENCE_FOUND = "EVIDENCE_FOUND"
    NEEDS_VERIFICATION = "NEEDS_VERIFICATION"
    VERIFIED = "VERIFIED"
    BLOCKED = "BLOCKED"
    INCOMPLETE = "INCOMPLETE"
    UNCERTAIN = "UNCERTAIN"


class ProjectRequirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "project_requirements"
    __table_args__ = (
        UniqueConstraint("project_id", "requirement_code", name="uq_project_req_code"),
        Index("ix_requirements_project_id", "project_id"),
        Index("ix_requirements_org_id", "organization_id"),
        Index("ix_requirements_status", "project_id", "current_status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    requirement_code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="MEDIUM")
    acceptance_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=RequirementStatus.NOT_STARTED.value,
    )
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    project: Mapped["Project"] = relationship(back_populates="requirements")
