from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User


class AuditRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, log: AuditLog) -> AuditLog:
        self.db.add(log)
        self.db.flush()
        return log

    def list_by_organization(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[tuple[AuditLog, str | None]], int]:
        filters = [AuditLog.organization_id == organization_id]
        total = int(self.db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0)

        stmt = (
            select(AuditLog, User.full_name)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .where(*filters)
            .order_by(desc(AuditLog.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.execute(stmt).all()), total

    def list_by_project(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[tuple[AuditLog, str | None]], int]:
        filters = [
            AuditLog.organization_id == organization_id,
            AuditLog.project_id == project_id,
        ]
        total = int(self.db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0)

        stmt = (
            select(AuditLog, User.full_name)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .where(*filters)
            .order_by(desc(AuditLog.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.execute(stmt).all()), total
