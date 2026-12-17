from uuid import UUID

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.requirement import ProjectRequirement, RequirementStatus


class ProjectRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, project_id: UUID) -> Project | None:
        return self.db.get(Project, project_id)

    def list_paginated(
        self,
        organization_id: UUID,
        *,
        search: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Project], int]:
        filters = [Project.organization_id == organization_id]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(or_(Project.name.ilike(pattern), Project.description.ilike(pattern)))
        if status:
            filters.append(Project.status == status)
        if priority:
            filters.append(Project.priority == priority)

        count_stmt = select(func.count(Project.id)).where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        sort_column_map = {
            "name": Project.name,
            "status": Project.status,
            "priority": Project.priority,
            "start_date": Project.start_date,
            "target_date": Project.target_date,
            "created_at": Project.created_at,
            "updated_at": Project.updated_at,
        }
        sort_column = sort_column_map.get(sort_by, Project.created_at)
        order_expr = asc(sort_column) if sort_order.lower() == "asc" else desc(sort_column)

        stmt = (
            select(Project)
            .where(*filters)
            .order_by(order_expr)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def get_requirement_counts(self, project_ids: list[UUID]) -> dict[UUID, tuple[int, int]]:
        """Return mapping of project_id -> (total_requirements, verified_requirements)."""
        if not project_ids:
            return {}

        stmt = (
            select(
                ProjectRequirement.project_id,
                func.count(ProjectRequirement.id),
                func.count(ProjectRequirement.id).filter(
                    ProjectRequirement.current_status == RequirementStatus.VERIFIED.value
                ),
            )
            .where(ProjectRequirement.project_id.in_(project_ids))
            .group_by(ProjectRequirement.project_id)
        )
        result: dict[UUID, tuple[int, int]] = {}
        for proj_id, total_cnt, verified_cnt in self.db.execute(stmt).all():
            result[proj_id] = (int(total_cnt or 0), int(verified_cnt or 0))
        return result

    def create(self, project: Project) -> Project:
        self.db.add(project)
        self.db.flush()
        return project

    def delete(self, project: Project) -> None:
        self.db.delete(project)
        self.db.flush()
