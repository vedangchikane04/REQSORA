import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class AIAnalysisRun(UUIDPrimaryKeyMixin, Base):
    """Audit record of LLM provider executions and structured JSON outputs."""

    __tablename__ = "ai_analysis_runs"
    __table_args__ = (
        Index("ix_ai_runs_org_proj", "organization_id", "project_id"),
        Index("ix_ai_runs_type_created", "analysis_type", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    analysis_type: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class RequirementAISuggestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reviewable AI requirement analysis and extraction suggestions (never auto-modifies approved requirements)."""

    __tablename__ = "requirement_ai_suggestions"
    __table_args__ = (
        Index("ix_req_ai_suggestions_org_proj", "organization_id", "project_id"),
        Index("ix_req_ai_suggestions_req", "requirement_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    requirement_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_requirements.id", ondelete="CASCADE"),
        nullable=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    suggested_title: Mapped[str] = mapped_column(String(255), nullable=False)
    requirement_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="FUNCTIONAL"
    )
    intent: Mapped[str | None] = mapped_column(Text, nullable=True)
    acceptance_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    dependencies: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    deliverables: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    constraints: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    ambiguities: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    missing_information: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    conflicting_requirements: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    client_commitments: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_REVIEW"
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RiskHistory(UUIDPrimaryKeyMixin, Base):
    """Historical project risk score snapshots for trend analysis."""

    __tablename__ = "risk_history"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_risk_history_org_idem"
        ),
        Index("ix_risk_history_org_proj_recorded", "organization_id", "project_id", "recorded_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    overall_risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    factor_breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ChangeRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal project change request management with human approval routing."""

    __tablename__ = "change_requests"
    __table_args__ = (
        Index("ix_change_requests_org_proj", "organization_id", "project_id"),
        Index("ix_change_requests_status", "project_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requester_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requester_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False, default="INTERNAL")
    affected_requirement_ids: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    scope_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    schedule_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_impact: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ai_impact_analysis: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    supporting_evidence: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType, nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class GeneratedReport(UUIDPrimaryKeyMixin, Base):
    """Persisted project & organization analytical reports with source attribution."""

    __tablename__ = "generated_reports"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_generated_reports_org_idem"
        ),
        Index("ix_generated_reports_org_proj", "organization_id", "project_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    source_references: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBType, nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    storage_backend: Mapped[str | None] = mapped_column(String(32), nullable=True)
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_format: Mapped[str] = mapped_column(String(32), nullable=False, default="JSON")
    source_workflow: Mapped[str | None] = mapped_column(String(160), nullable=True)
    generated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
