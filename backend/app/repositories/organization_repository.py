from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.organization import Organization, OrganizationMember
from app.models.project import Project


class OrganizationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, organization_id: UUID) -> Organization | None:
        return self.db.get(Organization, organization_id)

    def get_by_slug(self, slug: str) -> Organization | None:
        stmt = select(Organization).where(Organization.slug == slug)
        return self.db.scalar(stmt)

    def list_for_user(self, user_id: UUID) -> list[tuple[Organization, str]]:
        stmt = (
            select(Organization, OrganizationMember.role)
            .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
            .where(OrganizationMember.user_id == user_id)
            .order_by(Organization.created_at.asc())
        )
        return list(self.db.execute(stmt).all())

    def get_membership(self, organization_id: UUID, user_id: UUID) -> OrganizationMember | None:
        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id,
        )
        return self.db.scalar(stmt)

    def list_members(self, organization_id: UUID) -> list[OrganizationMember]:
        stmt = (
            select(OrganizationMember)
            .options(joinedload(OrganizationMember.user))
            .where(OrganizationMember.organization_id == organization_id)
            .order_by(OrganizationMember.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def count_members(self, organization_id: UUID) -> int:
        stmt = select(func.count(OrganizationMember.id)).where(
            OrganizationMember.organization_id == organization_id
        )
        return int(self.db.scalar(stmt) or 0)

    def count_projects(self, organization_id: UUID) -> int:
        stmt = select(func.count(Project.id)).where(Project.organization_id == organization_id)
        return int(self.db.scalar(stmt) or 0)

    def create(self, name: str, slug: str) -> Organization:
        org = Organization(name=name.strip(), slug=slug)
        self.db.add(org)
        self.db.flush()
        return org

    def add_member(self, organization_id: UUID, user_id: UUID, role: str) -> OrganizationMember:
        member = OrganizationMember(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
        )
        self.db.add(member)
        self.db.flush()
        return member
