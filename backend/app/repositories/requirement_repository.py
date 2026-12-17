from uuid import UUID

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.requirement import ProjectRequirement


class RequirementRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, requirement_id: UUID) -> ProjectRequirement | None:
        return self.db.get(ProjectRequirement, requirement_id)

    def get_by_code(self, project_id: UUID, requirement_code: str) -> ProjectRequirement | None:
        stmt = select(ProjectRequirement).where(
            ProjectRequirement.project_id == project_id,
            ProjectRequirement.requirement_code == requirement_code.strip(),
        )
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        project_id: UUID,
        organization_id: UUID,
        *,
        search: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        category: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ProjectRequirement], int]:
        filters = [
            ProjectRequirement.project_id == project_id,
            ProjectRequirement.organization_id == organization_id,
        ]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    ProjectRequirement.requirement_code.ilike(pattern),
                    ProjectRequirement.title.ilike(pattern),
                    ProjectRequirement.description.ilike(pattern),
                )
            )
        if status:
            filters.append(ProjectRequirement.current_status == status)
        if priority:
            filters.append(ProjectRequirement.priority == priority)
        if category:
            filters.append(ProjectRequirement.category == category)

        count_stmt = select(func.count(ProjectRequirement.id)).where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        sort_column_map = {
            "requirement_code": ProjectRequirement.requirement_code,
            "title": ProjectRequirement.title,
            "priority": ProjectRequirement.priority,
            "current_status": ProjectRequirement.current_status,
            "created_at": ProjectRequirement.created_at,
            "updated_at": ProjectRequirement.updated_at,
        }
        sort_column = sort_column_map.get(sort_by, ProjectRequirement.created_at)
        order_expr = asc(sort_column) if sort_order.lower() == "asc" else desc(sort_column)

        stmt = (
            select(ProjectRequirement)
            .where(*filters)
            .order_by(order_expr)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, requirement: ProjectRequirement) -> ProjectRequirement:
        self.db.add(requirement)
        self.db.flush()
        return requirement

    def delete(self, requirement: ProjectRequirement) -> None:
        self.db.delete(requirement)
        self.db.flush()
