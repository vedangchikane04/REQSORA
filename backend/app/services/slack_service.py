import math
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.encryption import decrypt_secret, encrypt_secret
from app.models.intelligence import DevelopmentEvent
from app.models.mixins import utcnow
from app.models.slack import SlackChannelMapping, SlackMessage, SlackWorkspace
from app.schemas.common import PaginatedResponse
from app.schemas.integrations import (
    IntegrationSyncLogResponse,
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectSlackOverviewResponse,
    SlackChannelMappingCreateRequest,
    SlackChannelMappingResponse,
    SlackMessageResponse,
    SlackRemoteChannel,
    SlackStatusResponse,
    SlackSyncResult,
    SlackWorkspaceResponse,
)
from app.services.audit_service import AuditService
from app.services.integration_common import (
    create_oauth_state_token,
    list_sync_logs,
    record_sync_log,
    verify_oauth_state_token,
)
from app.services.slack_client import SlackAPIClient, SlackAPIError


def _slack_ts_to_dt(ts: str | None) -> datetime:
    if not ts:
        return utcnow()
    try:
        epoch = float(ts.split(".")[0])
        return datetime.fromtimestamp(epoch, tz=timezone.utc)
    except Exception:
        return utcnow()


class SlackIntegrationService:
    """Manages Slack OAuth workspaces, authorized channel mappings, and discussion ingestion."""

    def __init__(
        self,
        db: Session,
        client: SlackAPIClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.client = client or SlackAPIClient(self.settings)
        self.audit = AuditService(db)

    def get_status(self, organization_id: UUID) -> SlackStatusResponse:
        workspaces = list(
            self.db.scalars(
                select(SlackWorkspace)
                .where(SlackWorkspace.organization_id == organization_id)
                .order_by(desc(SlackWorkspace.connected_at))
            ).all()
        )
        mapped_count = int(
            self.db.scalar(
                select(func.count(SlackChannelMapping.id)).where(
                    SlackChannelMapping.organization_id == organization_id
                )
            )
            or 0
        )
        msg_count = int(
            self.db.scalar(
                select(func.count(SlackMessage.id)).where(
                    SlackMessage.organization_id == organization_id
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db, organization_id=organization_id, provider="SLACK", limit=10
        )
        return SlackStatusResponse(
            configured=self.settings.is_slack_configured,
            signing_secret_configured=bool((self.settings.SLACK_SIGNING_SECRET or "").strip()),
            connected=any(w.status == "ACTIVE" for w in workspaces),
            workspaces=[SlackWorkspaceResponse.model_validate(w) for w in workspaces],
            mapped_channel_count=mapped_count,
            message_count=msg_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def generate_oauth_url(self, organization_id: UUID, user_id: UUID) -> OAuthUrlResponse:
        state = create_oauth_state_token(
            purpose="slack_oauth_state",
            organization_id=organization_id,
            user_id=user_id,
            settings=self.settings,
        )
        try:
            url = self.client.build_authorize_url(state)
        except SlackAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return OAuthUrlResponse(auth_url=url, state=state, expires_in_minutes=15)

    def handle_oauth_callback(
        self, *, organization_id: UUID, user_id: UUID, payload: OAuthCallbackRequest
    ) -> SlackWorkspaceResponse:
        state_org_id, state_user_id = verify_oauth_state_token(
            payload.state, expected_purpose="slack_oauth_state", settings=self.settings
        )
        if state_org_id != organization_id or state_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Slack OAuth state does not match active user or organization.",
            )

        try:
            data = self.client.exchange_code(payload.code)
        except SlackAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        team = data.get("team") or {}
        team_id = str(team.get("id") or "")
        team_name = str(team.get("name") or team_id)
        bot_token = data.get("access_token")
        if not team_id or not bot_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Slack OAuth response missing team or bot token.",
            )

        existing = self.db.scalar(
            select(SlackWorkspace).where(SlackWorkspace.team_id == team_id)
        )
        if existing is not None and existing.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This Slack workspace is already connected to another REQSORA organization.",
            )

        now = utcnow()
        if existing is None:
            existing = SlackWorkspace(
                organization_id=organization_id,
                team_id=team_id,
                team_name=team_name,
                bot_user_id=data.get("bot_user_id"),
                bot_token_enc=encrypt_secret(bot_token),
                scopes=data.get("scope"),
                status="ACTIVE",
                connected_by_user_id=user_id,
                connected_at=now,
            )
            self.db.add(existing)
        else:
            existing.team_name = team_name
            existing.bot_user_id = data.get("bot_user_id") or existing.bot_user_id
            existing.bot_token_enc = encrypt_secret(bot_token)
            existing.scopes = data.get("scope") or existing.scopes
            existing.status = "ACTIVE"
            existing.last_error = None

        self.db.flush()
        self.audit.record_event(
            action="slack.workspace_connected",
            entity_type="slack_workspace",
            entity_id=existing.id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"team_id": team_id, "team_name": team_name},
        )
        self.db.commit()
        self.db.refresh(existing)
        return SlackWorkspaceResponse.model_validate(existing)

    def disconnect_workspace(
        self, organization_id: UUID, workspace_id: UUID, user_id: UUID
    ) -> None:
        ws = self.db.scalar(
            select(SlackWorkspace).where(
                SlackWorkspace.id == workspace_id,
                SlackWorkspace.organization_id == organization_id,
            )
        )
        if ws is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Slack workspace not found."
            )
        team_name = ws.team_name
        self.db.delete(ws)
        self.audit.record_event(
            action="slack.workspace_disconnected",
            entity_type="slack_workspace",
            entity_id=workspace_id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"team_name": team_name},
        )
        self.db.commit()

    def discover_channels(
        self, organization_id: UUID, workspace_id: UUID
    ) -> list[SlackRemoteChannel]:
        ws = self.db.scalar(
            select(SlackWorkspace).where(
                SlackWorkspace.id == workspace_id,
                SlackWorkspace.organization_id == organization_id,
            )
        )
        if ws is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Slack workspace not found."
            )
        bot_token = decrypt_secret(ws.bot_token_enc)
        if not bot_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Slack workspace bot token missing; reconnect Slack.",
            )
        try:
            channels = self.client.list_channels(bot_token)
        except SlackAPIError as exc:
            ws.last_error = exc.message
            self.db.commit()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        return [
            SlackRemoteChannel(
                id=str(ch["id"]),
                name=str(ch.get("name") or ch["id"]),
                is_private=bool(ch.get("is_private", False)),
                is_member=bool(ch.get("is_member", False)),
                num_members=ch.get("num_members"),
            )
            for ch in channels
        ]

    def get_project_overview(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectSlackOverviewResponse:
        workspaces = list(
            self.db.scalars(
                select(SlackWorkspace).where(SlackWorkspace.organization_id == organization_id)
            ).all()
        )
        mappings = list(
            self.db.scalars(
                select(SlackChannelMapping)
                .where(
                    SlackChannelMapping.organization_id == organization_id,
                    SlackChannelMapping.project_id == project_id,
                )
                .order_by(SlackChannelMapping.channel_name.asc())
            ).all()
        )
        msg_count = int(
            self.db.scalar(
                select(func.count(SlackMessage.id)).where(
                    SlackMessage.organization_id == organization_id,
                    SlackMessage.project_id == project_id,
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db,
            organization_id=organization_id,
            project_id=project_id,
            provider="SLACK",
            limit=10,
        )
        return ProjectSlackOverviewResponse(
            connected=any(w.status == "ACTIVE" for w in workspaces),
            workspaces=[SlackWorkspaceResponse.model_validate(w) for w in workspaces],
            mappings=[SlackChannelMappingResponse.model_validate(m) for m in mappings],
            message_count=msg_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def map_channel(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        payload: SlackChannelMappingCreateRequest,
    ) -> tuple[SlackChannelMappingResponse, SlackSyncResult | None]:
        ws = self.db.scalar(
            select(SlackWorkspace).where(
                SlackWorkspace.id == payload.slack_workspace_id,
                SlackWorkspace.organization_id == organization_id,
            )
        )
        if ws is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Slack workspace not found in this organization.",
            )
        existing = self.db.scalar(
            select(SlackChannelMapping).where(
                SlackChannelMapping.project_id == project_id,
                SlackChannelMapping.slack_workspace_id == ws.id,
                SlackChannelMapping.channel_id == payload.channel_id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slack channel #{payload.channel_name} is already mapped to this project.",
            )

        mapping = SlackChannelMapping(
            organization_id=organization_id,
            project_id=project_id,
            slack_workspace_id=ws.id,
            channel_id=payload.channel_id.strip(),
            channel_name=payload.channel_name.strip().lstrip("#"),
            is_private=payload.is_private,
            sync_enabled=True,
            last_sync_status="NEVER_SYNCED",
        )
        self.db.add(mapping)
        self.db.flush()

        self.audit.record_event(
            action="slack.channel_mapped",
            entity_type="slack_channel_mapping",
            entity_id=mapping.id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"channel_name": mapping.channel_name, "channel_id": mapping.channel_id},
        )

        sync_result: SlackSyncResult | None = None
        if payload.trigger_initial_sync and ws.status == "ACTIVE":
            sync_result = self._sync_single_mapping(
                ws, mapping, incremental=False, user_id=user_id
            )

        self.db.commit()
        self.db.refresh(mapping)
        return SlackChannelMappingResponse.model_validate(mapping), sync_result

    def unmap_channel(
        self, organization_id: UUID, project_id: UUID, mapping_id: UUID, user_id: UUID
    ) -> None:
        mapping = self.db.scalar(
            select(SlackChannelMapping).where(
                SlackChannelMapping.id == mapping_id,
                SlackChannelMapping.organization_id == organization_id,
                SlackChannelMapping.project_id == project_id,
            )
        )
        if mapping is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Slack channel mapping not found."
            )
        chan_name = mapping.channel_name
        self.db.delete(mapping)
        self.audit.record_event(
            action="slack.channel_unmapped",
            entity_type="slack_channel_mapping",
            entity_id=mapping_id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"channel_name": chan_name},
        )
        self.db.commit()

    def upsert_slack_message(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        mapping: SlackChannelMapping,
        raw_msg: dict[str, Any],
        user_name: str | None,
    ) -> SlackMessage | None:
        text = str(raw_msg.get("text") or "").strip()
        msg_ts = str(raw_msg.get("ts") or "")
        if not msg_ts or not text:
            return None

        thread_ts = raw_msg.get("thread_ts")
        is_reply = bool(thread_ts and thread_ts != msg_ts)
        posted_at = _slack_ts_to_dt(msg_ts)
        attachments = [
            {
                "title": a.get("title") or a.get("name"),
                "url": a.get("title_link") or a.get("url_private") or a.get("permalink"),
                "mimetype": a.get("mimetype"),
            }
            for a in (raw_msg.get("attachments") or raw_msg.get("files") or [])
        ] or None

        msg = self.db.scalar(
            select(SlackMessage).where(
                SlackMessage.project_id == project_id,
                SlackMessage.channel_id == mapping.channel_id,
                SlackMessage.message_ts == msg_ts,
            )
        )
        if msg is None:
            msg = SlackMessage(
                organization_id=organization_id,
                project_id=project_id,
                slack_channel_mapping_id=mapping.id,
                channel_id=mapping.channel_id,
                channel_name=mapping.channel_name,
                message_ts=msg_ts,
                thread_ts=thread_ts,
                is_thread_reply=is_reply,
                user_id_external=raw_msg.get("user"),
                user_name=user_name or raw_msg.get("user"),
                text=text,
                attachments=attachments,
                reactions=raw_msg.get("reactions"),
                permalink=raw_msg.get("permalink"),
                posted_at=posted_at,
            )
            self.db.add(msg)
        else:
            msg.text = text
            msg.user_name = user_name or msg.user_name
            msg.attachments = attachments or msg.attachments

        # Mirror into DevelopmentEvent as supporting discussion context (never formal approval)
        ev = self.db.scalar(
            select(DevelopmentEvent).where(
                DevelopmentEvent.project_id == project_id,
                DevelopmentEvent.source_provider == "SLACK",
                DevelopmentEvent.event_type == "SLACK_DISCUSSION",
                DevelopmentEvent.external_id == f"{mapping.channel_id}:{msg_ts}",
            )
        )
        if ev is None:
            ev = DevelopmentEvent(
                organization_id=organization_id,
                project_id=project_id,
                source_provider="SLACK",
                event_type="SLACK_DISCUSSION",
                external_id=f"{mapping.channel_id}:{msg_ts}",
                author_identifier=user_name or raw_msg.get("user"),
                branch_name=f"#{mapping.channel_name}",
                html_url=raw_msg.get("permalink"),
                title=f"#{mapping.channel_name}: {text[:240]}",
                payload={
                    "channel_id": mapping.channel_id,
                    "channel_name": mapping.channel_name,
                    "thread_ts": thread_ts,
                    "is_thread_reply": is_reply,
                    "is_formal_approval": False,
                },
                occurred_at=posted_at,
            )
            self.db.add(ev)
        self.db.flush()
        return msg

    def _sync_single_mapping(
        self,
        ws: SlackWorkspace,
        mapping: SlackChannelMapping,
        *,
        incremental: bool,
        user_id: UUID | None,
    ) -> SlackSyncResult:
        now = utcnow()
        mapping.last_sync_status = "SYNCING"
        self.db.flush()

        bot_token = decrypt_secret(ws.bot_token_enc)
        if not bot_token:
            return SlackSyncResult(
                mapping_id=mapping.id,
                channel_name=mapping.channel_name,
                status="FAILED",
                error="Missing Slack bot token.",
                synced_at=now,
            )

        oldest = mapping.last_cursor_ts if (incremental and mapping.last_cursor_ts) else None
        user_cache: dict[str, str | None] = {}
        synced_count = 0
        latest_ts = mapping.last_cursor_ts

        try:
            messages = self.client.get_channel_history(
                bot_token, mapping.channel_id, oldest=oldest, limit=50
            )
            for m in messages:
                if m.get("subtype") in {"channel_join", "channel_leave"}:
                    continue
                ext_uid = m.get("user")
                if ext_uid and ext_uid not in user_cache:
                    user_cache[ext_uid] = self.client.get_user_name(bot_token, ext_uid)
                if self.upsert_slack_message(
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    mapping=mapping,
                    raw_msg=m,
                    user_name=user_cache.get(ext_uid) if ext_uid else None,
                ):
                    synced_count += 1
                    ts_val = str(m.get("ts") or "")
                    if not latest_ts or ts_val > latest_ts:
                        latest_ts = ts_val

                # Fetch thread replies when present
                if int(m.get("reply_count") or 0) > 0 and m.get("ts"):
                    replies = self.client.get_thread_replies(
                        bot_token, mapping.channel_id, str(m["ts"]), limit=30
                    )
                    for r in replies:
                        if str(r.get("ts")) == str(m.get("ts")):
                            continue
                        r_uid = r.get("user")
                        if r_uid and r_uid not in user_cache:
                            user_cache[r_uid] = self.client.get_user_name(bot_token, r_uid)
                        if self.upsert_slack_message(
                            organization_id=mapping.organization_id,
                            project_id=mapping.project_id,
                            mapping=mapping,
                            raw_msg=r,
                            user_name=user_cache.get(r_uid) if r_uid else None,
                        ):
                            synced_count += 1

            mapping.last_cursor_ts = latest_ts
            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
            mapping.last_sync_error = None
            ws.last_synced_at = now
            ws.last_sync_status = "SUCCESS"
            ws.last_error = None

            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="SLACK",
                sync_mode="INCREMENTAL" if oldest else "MANUAL",
                status_val="SUCCESS",
                items_synced=synced_count,
                details={"channel_name": mapping.channel_name},
                triggered_by_user_id=user_id,
            )
            self.audit.record_event(
                action="slack.messages_synced",
                entity_type="slack_channel_mapping",
                entity_id=mapping.id,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                actor_type="USER" if user_id else "SYSTEM",
                actor_id=user_id,
                metadata={"channel_name": mapping.channel_name, "count": synced_count},
            )
            return SlackSyncResult(
                mapping_id=mapping.id,
                channel_name=mapping.channel_name,
                status="SUCCESS",
                messages_synced=synced_count,
                synced_at=now,
            )
        except Exception as exc:
            err = str(exc)
            mapping.last_synced_at = now
            mapping.last_sync_status = "FAILED"
            mapping.last_sync_error = err[:1000]
            ws.last_sync_status = "FAILED"
            ws.last_error = err[:1000]
            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="SLACK",
                sync_mode="INCREMENTAL" if oldest else "MANUAL",
                status_val="FAILED",
                items_synced=0,
                error_message=err[:1000],
                triggered_by_user_id=user_id,
            )
            return SlackSyncResult(
                mapping_id=mapping.id,
                channel_name=mapping.channel_name,
                status="FAILED",
                messages_synced=0,
                error=err,
                synced_at=now,
            )

    def sync_project(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        mapping_id: UUID | None = None,
        incremental: bool = True,
    ) -> list[SlackSyncResult]:
        stmt = select(SlackChannelMapping).where(
            SlackChannelMapping.organization_id == organization_id,
            SlackChannelMapping.project_id == project_id,
        )
        if mapping_id is not None:
            stmt = stmt.where(SlackChannelMapping.id == mapping_id)
        mappings = list(self.db.scalars(stmt).all())
        if not mappings:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No mapped Slack channels found for this project.",
            )

        results: list[SlackSyncResult] = []
        for m in mappings:
            ws = self.db.get(SlackWorkspace, m.slack_workspace_id)
            if ws is None or ws.status != "ACTIVE":
                results.append(
                    SlackSyncResult(
                        mapping_id=m.id,
                        channel_name=m.channel_name,
                        status="FAILED",
                        error="Slack workspace is not active.",
                        synced_at=utcnow(),
                    )
                )
                continue
            results.append(
                self._sync_single_mapping(ws, m, incremental=incremental, user_id=user_id)
            )
        self.db.commit()
        return results

    def list_messages(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> PaginatedResponse[SlackMessageResponse]:
        stmt = select(SlackMessage).where(
            SlackMessage.organization_id == organization_id,
            SlackMessage.project_id == project_id,
        )
        count_stmt = select(func.count(SlackMessage.id)).where(
            SlackMessage.organization_id == organization_id,
            SlackMessage.project_id == project_id,
        )
        if search and search.strip():
            pat = f"%{search.strip()}%"
            stmt = stmt.where(SlackMessage.text.ilike(pat))
            count_stmt = count_stmt.where(SlackMessage.text.ilike(pat))

        total = int(self.db.scalar(count_stmt) or 0)
        rows = list(
            self.db.scalars(
                stmt.order_by(desc(SlackMessage.posted_at))
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=[SlackMessageResponse.model_validate(m) for m in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
