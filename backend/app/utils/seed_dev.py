"""
Explicit development-only database seeder.
Run manually with: python -m app.utils.seed_dev
Never imported or invoked automatically by the application.
"""
from datetime import date, timedelta

from app.core.database import SessionLocal
from app.core.logging import logger
from app.core.permissions import OrgRole
from app.core.security import hash_password
from app.models.organization import Organization, OrganizationMember
from app.models.project import Project, ProjectPriority, ProjectStatus
from app.models.requirement import ProjectRequirement, RequirementStatus
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.services.audit_service import AuditService


def run_seed() -> None:
    db = SessionLocal()
    try:
        user_repo = UserRepository(db)
        org_repo = OrganizationRepository(db)
        audit = AuditService(db)

        demo_email = "alex.morgan@acme-delivery.dev"
        user = user_repo.get_by_email(demo_email)
        if user is None:
            user = User(
                email=demo_email,
                password_hash=hash_password("DeliveryGuard123!"),
                full_name="Alex Morgan",
            )
            db.add(user)
            db.flush()

        org = org_repo.get_by_slug("acme-engineering")
        if org is None:
            org = Organization(name="Acme Engineering Services", slug="acme-engineering")
            db.add(org)
            db.flush()
            db.add(
                OrganizationMember(
                    organization_id=org.id,
                    user_id=user.id,
                    role=OrgRole.OWNER.value,
                )
            )
            audit.record_event(
                organization_id=org.id,
                actor_type="USER",
                actor_id=user.id,
                action="ORGANIZATION_CREATED",
                entity_type="ORGANIZATION",
                entity_id=org.id,
                metadata={"name": org.name, "seed": True},
            )

        existing_projects = org_repo.count_projects(org.id)
        if existing_projects == 0:
            today = date.today()
            p1 = Project(
                organization_id=org.id,
                name="Enterprise Billing Portal v2",
                description="Multi-currency invoicing, automated tax compliance, and customer self-service billing.",
                status=ProjectStatus.ACTIVE.value,
                priority=ProjectPriority.HIGH.value,
                start_date=today - timedelta(days=20),
                target_date=today + timedelta(days=45),
                created_by=user.id,
            )
            p2 = Project(
                organization_id=org.id,
                name="Partner SSO & SCIM Provisioning",
                description="SAML 2.0 enterprise SSO and automated directory sync for agency clients.",
                status=ProjectStatus.PLANNING.value,
                priority=ProjectPriority.CRITICAL.value,
                start_date=today,
                target_date=today + timedelta(days=60),
                created_by=user.id,
            )
            db.add_all([p1, p2])
            db.flush()

            reqs = [
                ProjectRequirement(
                    project_id=p1.id,
                    organization_id=org.id,
                    requirement_code="REQ-101",
                    title="Support multi-currency invoice PDF generation",
                    description="Generate localized PDF invoices in USD, EUR, and GBP with exchange rate snapshot.",
                    category="Billing",
                    priority=ProjectPriority.HIGH.value,
                    acceptance_criteria="Given an invoice in EUR, PDF renders currency symbol and conversion rate timestamp.",
                    current_status=RequirementStatus.VERIFIED.value,
                ),
                ProjectRequirement(
                    project_id=p1.id,
                    organization_id=org.id,
                    requirement_code="REQ-102",
                    title="Webhook retry queue for failed payment events",
                    description="Exponential backoff retries for payment gateway webhook deliveries.",
                    category="Reliability",
                    priority=ProjectPriority.CRITICAL.value,
                    acceptance_criteria="Failed events retry up to 5 times with dead-letter visibility.",
                    current_status=RequirementStatus.NEEDS_VERIFICATION.value,
                ),
                ProjectRequirement(
                    project_id=p2.id,
                    organization_id=org.id,
                    requirement_code="REQ-201",
                    title="SAML 2.0 IdP metadata XML import",
                    description="Organization admins can upload IdP metadata XML to configure SSO.",
                    category="Security",
                    priority=ProjectPriority.CRITICAL.value,
                    acceptance_criteria="Valid XML parses entityID, SSO URL, and X.509 certificate.",
                    current_status=RequirementStatus.IN_PROGRESS.value,
                ),
            ]
            db.add_all(reqs)
            audit.record_event(
                organization_id=org.id,
                project_id=p1.id,
                actor_type="USER",
                actor_id=user.id,
                action="PROJECT_CREATED",
                entity_type="PROJECT",
                entity_id=p1.id,
                metadata={"name": p1.name, "seed": True},
            )

        db.commit()
        logger.info("Development seed completed (demo login: %s / DeliveryGuard123!)", demo_email)
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
