import math
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.schemas.common import PaginatedResponse
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.audit_service import AuditService


class ProjectService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProjectRepository(db)
        self.audit_service = AuditService(db)

    def _to_response(self, project: Project, counts: tuple[int, int] = (0, 0)) -> ProjectResponse:
        total_req, verified_req = counts
        progress = round((verified_req / total_req) * 100.0, 1) if total_req > 0 else 0.0
        return ProjectResponse(
            id=project.id,
            organization_id=project.organization_id,
            name=project.name,
            description=project.description,
            status=project.status,
            priority=project.priority,
            start_date=project.start_date,
            target_date=project.target_date,
            created_by=project.created_by,
            requirement_count=total_req,
            verified_requirement_count=verified_req,
            progress_percentage=progress,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )

    def create_project(
        self,
        organization_id: UUID,
        actor: User,
        payload: ProjectCreate,
    ) -> ProjectResponse:
        project = Project(
            organization_id=organization_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            status=payload.status.value,
            priority=payload.priority.value,
            start_date=payload.start_date,
            target_date=payload.target_date,
            created_by=actor.id,
        )
        self.repo.create(project)
        self.audit_service.record_event(
            organization_id=organization_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=actor.id,
            action="PROJECT_CREATED",
            entity_type="PROJECT",
            entity_id=project.id,
            metadata={"name": project.name, "status": project.status, "priority": project.priority},
        )
        self.db.commit()
        self.db.refresh(project)
        return self._to_response(project, (0, 0))

    def list_projects(
        self,
        organization_id: UUID,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        priority_filter: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[ProjectResponse]:
        projects, total = self.repo.list_paginated(
            organization_id,
            search=search,
            status=status_filter,
            priority=priority_filter,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        counts_map = self.repo.get_requirement_counts([p.id for p in projects])
        items = [self._to_response(p, counts_map.get(p.id, (0, 0))) for p in projects]
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_project(self, project: Project) -> ProjectResponse:
        counts = self.repo.get_requirement_counts([project.id]).get(project.id, (0, 0))
        return self._to_response(project, counts)

    def update_project(
        self,
        project: Project,
        actor: User,
        payload: ProjectUpdate,
    ) -> ProjectResponse:
        updated_fields: list[str] = []
        data = payload.model_dump(exclude_unset=True)

        next_start = data.get("start_date", project.start_date)
        next_target = data.get("target_date", project.target_date)
        if next_start and next_target and next_target < next_start:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="target_date cannot be earlier than start_date",
            )

        for field, value in data.items():
            if field in {"status", "priority"} and value is not None:
                value = value.value
            elif isinstance(value, str):
                value = value.strip()
            if getattr(project, field) != value:
                setattr(project, field, value)
                updated_fields.append(field)

        if updated_fields:
            self.audit_service.record_event(
                organization_id=project.organization_id,
                project_id=project.id,
                actor_type="USER",
                actor_id=actor.id,
                action="PROJECT_UPDATED",
                entity_type="PROJECT",
                entity_id=project.id,
                metadata={"updated_fields": updated_fields, "name": project.name},
            )

        self.db.commit()
        self.db.refresh(project)
        counts = self.repo.get_requirement_counts([project.id]).get(project.id, (0, 0))
        return self._to_response(project, counts)

    def delete_project(self, project: Project, actor: User) -> None:
        org_id = project.organization_id
        project_id = project.id
        project_name = project.name

        self.repo.delete(project)
        self.audit_service.record_event(
            organization_id=org_id,
            project_id=None,
            actor_type="USER",
            actor_id=actor.id,
            action="PROJECT_DELETED",
            entity_type="PROJECT",
            entity_id=project_id,
            metadata={"name": project_name},
        )
        self.db.commit()
