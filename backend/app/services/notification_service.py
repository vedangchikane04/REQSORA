import smtplib
from email.message import EmailMessage
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import logger
from app.models.automation import Notification, NotificationPreference
from app.models.mixins import utcnow
from app.models.organization import OrganizationMember
from app.models.user import User
from app.schemas.governance import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)


class EmailProvider:
    """Abstracted email delivery supporting SMTP, console logging, or disabled mode."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def send_email(self, *, to_email: str, subject: str, body: str) -> str:
        mode = (self.settings.EMAIL_PROVIDER or "disabled").strip().lower()
        if mode == "disabled":
            return "SKIPPED"
        if mode == "console":
            logger.info("[EMAIL:CONSOLE] to=%s subject=%s", to_email, subject)
            return "SENT_CONSOLE"
        if mode == "smtp":
            if not self.settings.SMTP_HOST or not self.settings.SMTP_FROM_EMAIL:
                return "FAILED_CONFIG"
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = self.settings.SMTP_FROM_EMAIL
            msg["To"] = to_email
            msg.set_content(body)
            with smtplib.SMTP(self.settings.SMTP_HOST, self.settings.SMTP_PORT, timeout=10) as server:
                if self.settings.SMTP_USE_TLS:
                    server.starttls()
                if self.settings.SMTP_USERNAME and self.settings.SMTP_PASSWORD:
                    server.login(self.settings.SMTP_USERNAME, self.settings.SMTP_PASSWORD)
                server.send_message(msg)
            return "SENT"
        return "SKIPPED"


class NotificationService:
    """In-app and email notifications with user preferences and duplicate prevention."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.email_provider = EmailProvider(self.settings)

    def notify_organization_members(
        self,
        *,
        organization_id: UUID,
        project_id: UUID | None = None,
        event_type: str,
        title: str,
        message: str,
        severity: str = "INFO",
        entity_type: str | None = None,
        entity_id: UUID | None = None,
        dedup_key: str | None = None,
        roles: set[str] | None = None,
    ) -> list[Notification]:
        stmt = (
            select(OrganizationMember, User)
            .join(User, User.id == OrganizationMember.user_id)
            .where(OrganizationMember.organization_id == organization_id)
        )
        if roles:
            stmt = stmt.where(OrganizationMember.role.in_(list(roles)))
        rows = self.db.execute(stmt).all()

        created: list[Notification] = []
        for member, user in rows:
            pref = self.db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.organization_id == organization_id,
                    NotificationPreference.user_id == user.id,
                )
            )
            muted = set((pref.muted_event_types or []) if pref else [])
            if event_type in muted:
                continue
            in_app = pref.in_app_enabled if pref else True
            email_on = pref.email_enabled if pref else True
            if not in_app and not email_on:
                continue

            if dedup_key:
                existing = self.db.scalar(
                    select(Notification).where(
                        Notification.organization_id == organization_id,
                        Notification.user_id == user.id,
                        Notification.dedup_key == dedup_key,
                    )
                )
                if existing is not None:
                    continue

            email_status = "SKIPPED"
            if email_on:
                try:
                    email_status = self.email_provider.send_email(
                        to_email=user.email,
                        subject=f"[REQSORA] {title}",
                        body=message,
                    )
                except Exception:
                    email_status = "FAILED"

            if not in_app:
                continue

            notif = Notification(
                organization_id=organization_id,
                project_id=project_id,
                user_id=user.id,
                event_type=event_type,
                title=title[:255],
                message=message,
                severity=severity,
                entity_type=entity_type,
                entity_id=entity_id,
                dedup_key=dedup_key,
                is_read=False,
                email_status=email_status,
            )
            try:
                with self.db.begin_nested():
                    self.db.add(notif)
                    self.db.flush()
                created.append(notif)
            except IntegrityError:
                continue
        return created

    def list_for_user(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        unread_only: bool = False,
        limit: int = 50,
    ) -> dict:
        stmt = select(Notification).where(
            Notification.organization_id == organization_id,
            Notification.user_id == user_id,
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        items = list(
            self.db.scalars(stmt.order_by(desc(Notification.created_at)).limit(limit)).all()
        )
        unread_count = int(
            self.db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.organization_id == organization_id,
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )
        return {
            "unread_count": unread_count,
            "items": [NotificationResponse.model_validate(n) for n in items],
        }

    def mark_read(
        self, *, organization_id: UUID, user_id: UUID, notification_id: UUID | None = None
    ) -> int:
        stmt = select(Notification).where(
            Notification.organization_id == organization_id,
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        if notification_id is not None:
            stmt = stmt.where(Notification.id == notification_id)
        rows = list(self.db.scalars(stmt).all())
        now = utcnow()
        for n in rows:
            n.is_read = True
            n.read_at = now
        self.db.commit()
        return len(rows)

    def get_preferences(
        self, organization_id: UUID, user_id: UUID
    ) -> NotificationPreferenceResponse:
        pref = self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == organization_id,
                NotificationPreference.user_id == user_id,
            )
        )
        if pref is None:
            return NotificationPreferenceResponse(
                organization_id=organization_id,
                user_id=user_id,
                in_app_enabled=True,
                email_enabled=True,
                slack_enabled=True,
                digest_enabled=False,
                min_severity="INFO",
                muted_event_types=[],
            )
        return NotificationPreferenceResponse.model_validate(pref)

    def update_preferences(
        self,
        organization_id: UUID,
        user_id: UUID,
        payload: NotificationPreferenceUpdate,
    ) -> NotificationPreferenceResponse:
        pref = self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == organization_id,
                NotificationPreference.user_id == user_id,
            )
        )
        if pref is None:
            pref = NotificationPreference(
                organization_id=organization_id,
                user_id=user_id,
                in_app_enabled=payload.in_app_enabled,
                email_enabled=payload.email_enabled,
                slack_enabled=payload.slack_enabled,
                digest_enabled=payload.digest_enabled,
                min_severity=payload.min_severity,
                muted_event_types=payload.muted_event_types,
            )
            self.db.add(pref)
        else:
            pref.in_app_enabled = payload.in_app_enabled
            pref.email_enabled = payload.email_enabled
            pref.slack_enabled = payload.slack_enabled
            pref.digest_enabled = payload.digest_enabled
            pref.min_severity = payload.min_severity
            pref.muted_event_types = payload.muted_event_types
        self.db.commit()
        self.db.refresh(pref)
        return NotificationPreferenceResponse.model_validate(pref)
