import math
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.repositories.audit_repository import AuditRepository
from app.schemas.audit import AuditLogResponse
from app.schemas.common import PaginatedResponse


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuditRepository(db)

    def record_event(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: UUID | None = None,
        organization_id: UUID | None = None,
        project_id: UUID | None = None,
        actor_type: str = "USER",
        actor_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLog:
        log = AuditLog(
            organization_id=organization_id,
            project_id=project_id,
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            event_metadata=metadata,
        )
        return self.repo.create(log)

    @staticmethod
    def to_response(log: AuditLog, actor_name: str | None = None) -> AuditLogResponse:
        return AuditLogResponse(
            id=log.id,
            organization_id=log.organization_id,
            project_id=log.project_id,
            actor_type=log.actor_type,
            actor_id=log.actor_id,
            actor_name=actor_name,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            metadata=log.event_metadata,
            created_at=log.created_at,
        )

    def list_organization_activities(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AuditLogResponse]:
        rows, total = self.repo.list_by_organization(
            organization_id, page=page, page_size=page_size
        )
        items = [self.to_response(log, actor_name) for log, actor_name in rows]
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def list_project_activities(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AuditLogResponse]:
        rows, total = self.repo.list_by_project(
            organization_id, project_id, page=page, page_size=page_size
        )
        items = [self.to_response(log, actor_name) for log, actor_name in rows]
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
