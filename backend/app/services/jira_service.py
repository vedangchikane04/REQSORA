import math
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.encryption import decrypt_secret, encrypt_secret
from app.models.intelligence import DevelopmentEvent, ProjectTask
from app.models.jira import JiraConnection, JiraIssue, JiraProjectMapping
from app.models.mixins import ensure_utc, utcnow
from app.schemas.common import PaginatedResponse
from app.schemas.integrations import (
    IntegrationSyncLogResponse,
    JiraConnectionResponse,
    JiraIssueResponse,
    JiraProjectMappingCreateRequest,
    JiraProjectMappingResponse,
    JiraRemoteProject,
    JiraStatusResponse,
    JiraSyncResult,
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectJiraOverviewResponse,
)
from app.services.audit_service import AuditService
from app.services.integration_common import (
    create_oauth_state_token,
    list_sync_logs,
    record_sync_log,
    verify_oauth_state_token,
)
from app.services.jira_client import JiraAPIError, JiraCloudClient


def _extract_adf_text(node: Any) -> str:
    """Flatten Atlassian Document Format (ADF) or plain string to readable text."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        parts: list[str] = []
        if "text" in node and isinstance(node["text"], str):
            parts.append(node["text"])
        for child in node.get("content") or []:
            child_text = _extract_adf_text(child)
            if child_text:
                parts.append(child_text)
        return " ".join(parts).strip()
    if isinstance(node, list):
        return " ".join(_extract_adf_text(item) for item in node if item).strip()
    return str(node)


def _parse_jira_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _map_jira_status_to_task_status(status_cat: str | None, status_name: str) -> str:
    cat = (status_cat or "").lower()
    if cat == "done" or status_name.lower() in {"done", "closed", "resolved"}:
        return "DONE"
    if cat == "indeterminate" or "progress" in status_name.lower():
        return "IN_PROGRESS"
    return "OPEN"


class JiraIntegrationService:
    """Manages Jira Cloud OAuth connections, project mappings, and issue synchronization."""

    def __init__(
        self,
        db: Session,
        client: JiraCloudClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.client = client or JiraCloudClient(self.settings)
        self.audit = AuditService(db)

    def _get_valid_token(self, conn: JiraConnection) -> str:
        token = decrypt_secret(conn.access_token_enc)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Jira connection has no access token; reconnect Jira.",
            )
        now = utcnow()
        expires_at = ensure_utc(conn.token_expires_at)
        if expires_at and expires_at - timedelta(minutes=2) <= now:
            refresh_tok = decrypt_secret(conn.refresh_token_enc)
            if not refresh_tok:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Jira token expired and no refresh token is available.",
                )
            refreshed = self.client.refresh_access_token(refresh_tok)
            token = refreshed["access_token"]
            conn.access_token_enc = encrypt_secret(token)
            if refreshed.get("refresh_token"):
                conn.refresh_token_enc = encrypt_secret(refreshed["refresh_token"])
            expires_in = int(refreshed.get("expires_in", 3600))
            conn.token_expires_at = now + timedelta(seconds=expires_in)
            self.db.flush()
        return token

    def get_status(self, organization_id: UUID) -> JiraStatusResponse:
        conns = list(
            self.db.scalars(
                select(JiraConnection)
                .where(JiraConnection.organization_id == organization_id)
                .order_by(desc(JiraConnection.connected_at))
            ).all()
        )
        mapped_count = int(
            self.db.scalar(
                select(func.count(func.distinct(JiraProjectMapping.project_id))).where(
                    JiraProjectMapping.organization_id == organization_id
                )
            )
            or 0
        )
        issue_count = int(
            self.db.scalar(
                select(func.count(JiraIssue.id)).where(
                    JiraIssue.organization_id == organization_id
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db, organization_id=organization_id, provider="JIRA", limit=10
        )
        return JiraStatusResponse(
            configured=self.settings.is_jira_configured,
            webhook_configured=bool((self.settings.JIRA_WEBHOOK_SECRET or "").strip()),
            connected=any(c.status == "ACTIVE" for c in conns),
            connections=[JiraConnectionResponse.model_validate(c) for c in conns],
            mapped_project_count=mapped_count,
            issue_count=issue_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def generate_oauth_url(self, organization_id: UUID, user_id: UUID) -> OAuthUrlResponse:
        state = create_oauth_state_token(
            purpose="jira_oauth_state",
            organization_id=organization_id,
            user_id=user_id,
            settings=self.settings,
        )
        try:
            url = self.client.build_authorize_url(state)
        except JiraAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return OAuthUrlResponse(auth_url=url, state=state, expires_in_minutes=15)

    def handle_oauth_callback(
        self, *, organization_id: UUID, user_id: UUID, payload: OAuthCallbackRequest
    ) -> list[JiraConnectionResponse]:
        state_org_id, state_user_id = verify_oauth_state_token(
            payload.state, expected_purpose="jira_oauth_state", settings=self.settings
        )
        if state_org_id != organization_id or state_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Jira OAuth state does not match active user or organization.",
            )

        try:
            token_data = self.client.exchange_code(payload.code)
            access_token = token_data["access_token"]
            resources = self.client.get_accessible_resources(access_token)
        except JiraAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        if not resources:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No accessible Jira Cloud sites were returned for this account.",
            )

        now = utcnow()
        expires_in = int(token_data.get("expires_in", 3600))
        expires_at = now + timedelta(seconds=expires_in)
        refresh_token = token_data.get("refresh_token")
        scopes = token_data.get("scope")

        saved: list[JiraConnection] = []
        for site in resources:
            cloud_id = str(site["id"])
            conn = self.db.scalar(
                select(JiraConnection).where(
                    JiraConnection.organization_id == organization_id,
                    JiraConnection.cloud_id == cloud_id,
                )
            )
            if conn is None:
                conn = JiraConnection(
                    organization_id=organization_id,
                    cloud_id=cloud_id,
                    site_url=str(site.get("url") or ""),
                    site_name=str(site.get("name") or cloud_id),
                    access_token_enc=encrypt_secret(access_token),
                    refresh_token_enc=encrypt_secret(refresh_token),
                    token_expires_at=expires_at,
                    scopes=scopes,
                    status="ACTIVE",
                    connected_by_user_id=user_id,
                    connected_at=now,
                )
                self.db.add(conn)
            else:
                conn.site_url = str(site.get("url") or conn.site_url)
                conn.site_name = str(site.get("name") or conn.site_name)
                conn.access_token_enc = encrypt_secret(access_token)
                if refresh_token:
                    conn.refresh_token_enc = encrypt_secret(refresh_token)
                conn.token_expires_at = expires_at
                conn.scopes = scopes or conn.scopes
                conn.status = "ACTIVE"
                conn.last_error = None
            self.db.flush()
            saved.append(conn)

            self.audit.record_event(
                action="jira.connection_established",
                entity_type="jira_connection",
                entity_id=conn.id,
                organization_id=organization_id,
                actor_type="USER",
                actor_id=user_id,
                metadata={"cloud_id": cloud_id, "site_name": conn.site_name},
            )

        self.db.commit()
        for c in saved:
            self.db.refresh(c)
        return [JiraConnectionResponse.model_validate(c) for c in saved]

    def disconnect_connection(
        self, organization_id: UUID, connection_id: UUID, user_id: UUID
    ) -> None:
        conn = self.db.scalar(
            select(JiraConnection).where(
                JiraConnection.id == connection_id,
                JiraConnection.organization_id == organization_id,
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Jira connection not found."
            )
        site_name = conn.site_name
        self.db.delete(conn)
        self.audit.record_event(
            action="jira.connection_disconnected",
            entity_type="jira_connection",
            entity_id=connection_id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"site_name": site_name},
        )
        self.db.commit()

    def discover_projects(
        self, organization_id: UUID, connection_id: UUID
    ) -> list[JiraRemoteProject]:
        conn = self.db.scalar(
            select(JiraConnection).where(
                JiraConnection.id == connection_id,
                JiraConnection.organization_id == organization_id,
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Jira connection not found."
            )
        try:
            token = self._get_valid_token(conn)
            raw_projects = self.client.list_projects(token, conn.cloud_id)
        except JiraAPIError as exc:
            conn.last_error = exc.message
            self.db.commit()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        return [
            JiraRemoteProject(
                id=str(p["id"]),
                key=str(p["key"]),
                name=str(p["name"]),
                project_type_key=p.get("projectTypeKey"),
            )
            for p in raw_projects
        ]

    def get_project_overview(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectJiraOverviewResponse:
        conns = list(
            self.db.scalars(
                select(JiraConnection).where(JiraConnection.organization_id == organization_id)
            ).all()
        )
        mappings = list(
            self.db.scalars(
                select(JiraProjectMapping)
                .where(
                    JiraProjectMapping.organization_id == organization_id,
                    JiraProjectMapping.project_id == project_id,
                )
                .order_by(JiraProjectMapping.jira_project_key.asc())
            ).all()
        )
        issue_count = int(
            self.db.scalar(
                select(func.count(JiraIssue.id)).where(
                    JiraIssue.organization_id == organization_id,
                    JiraIssue.project_id == project_id,
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db,
            organization_id=organization_id,
            project_id=project_id,
            provider="JIRA",
            limit=10,
        )
        return ProjectJiraOverviewResponse(
            connected=any(c.status == "ACTIVE" for c in conns),
            connections=[JiraConnectionResponse.model_validate(c) for c in conns],
            mappings=[JiraProjectMappingResponse.model_validate(m) for m in mappings],
            issue_count=issue_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def map_project(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        payload: JiraProjectMappingCreateRequest,
    ) -> tuple[JiraProjectMappingResponse, JiraSyncResult | None]:
        conn = self.db.scalar(
            select(JiraConnection).where(
                JiraConnection.id == payload.jira_connection_id,
                JiraConnection.organization_id == organization_id,
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Jira connection not found in this organization.",
            )
        key = payload.jira_project_key.strip().upper()
        existing = self.db.scalar(
            select(JiraProjectMapping).where(
                JiraProjectMapping.project_id == project_id,
                JiraProjectMapping.jira_connection_id == conn.id,
                JiraProjectMapping.jira_project_key == key,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Jira project {key} is already mapped to this project.",
            )

        mapping = JiraProjectMapping(
            organization_id=organization_id,
            project_id=project_id,
            jira_connection_id=conn.id,
            jira_project_id=payload.jira_project_id,
            jira_project_key=key,
            jira_project_name=payload.jira_project_name.strip(),
            sync_enabled=True,
            last_sync_status="NEVER_SYNCED",
        )
        self.db.add(mapping)
        self.db.flush()

        self.audit.record_event(
            action="jira.project_mapped",
            entity_type="jira_project_mapping",
            entity_id=mapping.id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"jira_project_key": key},
        )

        sync_result: JiraSyncResult | None = None
        if payload.trigger_initial_sync and conn.status == "ACTIVE":
            sync_result = self._sync_single_mapping(
                conn, mapping, incremental=False, user_id=user_id
            )

        self.db.commit()
        self.db.refresh(mapping)
        return JiraProjectMappingResponse.model_validate(mapping), sync_result

    def unmap_project(
        self, organization_id: UUID, project_id: UUID, mapping_id: UUID, user_id: UUID
    ) -> None:
        mapping = self.db.scalar(
            select(JiraProjectMapping).where(
                JiraProjectMapping.id == mapping_id,
                JiraProjectMapping.organization_id == organization_id,
                JiraProjectMapping.project_id == project_id,
            )
        )
        if mapping is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Jira project mapping not found."
            )
        key = mapping.jira_project_key
        self.db.delete(mapping)
        self.audit.record_event(
            action="jira.project_unmapped",
            entity_type="jira_project_mapping",
            entity_id=mapping_id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"jira_project_key": key},
        )
        self.db.commit()

    def upsert_normalized_jira_issue(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        conn: JiraConnection,
        mapping: JiraProjectMapping | None,
        raw_issue: dict[str, Any],
        synced_at: datetime,
    ) -> JiraIssue:
        fields = raw_issue.get("fields") or {}
        issue_key = str(raw_issue["key"])
        ext_id = str(raw_issue["id"])
        status_obj = fields.get("status") or {}
        status_name = str(status_obj.get("name") or "To Do")
        status_cat = (status_obj.get("statusCategory") or {}).get("key")
        issue_type = str((fields.get("issuetype") or {}).get("name") or "Task")
        priority = (fields.get("priority") or {}).get("name")
        assignee = fields.get("assignee") or {}
        reporter = fields.get("reporter") or {}
        parent = fields.get("parent") or {}
        labels = list(fields.get("labels") or [])
        components = [str(c.get("name")) for c in (fields.get("components") or []) if c.get("name")]

        sprints = fields.get("customfield_10020") or []
        sprint_name: str | None = None
        if isinstance(sprints, list) and sprints:
            last_sprint = sprints[-1]
            if isinstance(last_sprint, dict):
                sprint_name = last_sprint.get("name")

        links: list[dict[str, Any]] = []
        for link in fields.get("issuelinks") or []:
            link_type = (link.get("type") or {}).get("name")
            if link.get("outwardIssue"):
                links.append(
                    {
                        "direction": "outward",
                        "type": link_type,
                        "key": link["outwardIssue"].get("key"),
                    }
                )
            if link.get("inwardIssue"):
                links.append(
                    {
                        "direction": "inward",
                        "type": link_type,
                        "key": link["inwardIssue"].get("key"),
                    }
                )

        comments_raw = (fields.get("comment") or {}).get("comments") or []
        comments = [
            {
                "id": c.get("id"),
                "author": (c.get("author") or {}).get("displayName"),
                "body": _extract_adf_text(c.get("body")),
                "created": c.get("created"),
            }
            for c in comments_raw[-10:]
        ]

        summary = str(fields.get("summary") or issue_key)[:300]
        description = _extract_adf_text(fields.get("description")) or None
        ext_url = f"{conn.site_url.rstrip('/')}/browse/{issue_key}" if conn.site_url else None
        ext_created = _parse_jira_dt(fields.get("created"))
        ext_updated = _parse_jira_dt(fields.get("updated"))

        issue = self.db.scalar(
            select(JiraIssue).where(
                JiraIssue.project_id == project_id, JiraIssue.issue_key == issue_key
            )
        )
        if issue is None:
            issue = JiraIssue(
                organization_id=organization_id,
                project_id=project_id,
                jira_connection_id=conn.id,
                jira_project_mapping_id=mapping.id if mapping else None,
                external_issue_id=ext_id,
                issue_key=issue_key,
                issue_type=issue_type,
                summary=summary,
                description=description,
                status=status_name,
                status_category=status_cat,
                priority=priority,
                assignee_name=assignee.get("displayName"),
                assignee_email=assignee.get("emailAddress"),
                reporter_name=reporter.get("displayName"),
                epic_key=parent.get("key"),
                sprint_name=sprint_name,
                labels=labels,
                components=components,
                issue_links=links,
                comments=comments,
                external_url=ext_url,
                external_created_at=ext_created,
                external_updated_at=ext_updated,
                last_synced_at=synced_at,
            )
            self.db.add(issue)
        else:
            issue.issue_type = issue_type
            issue.summary = summary
            issue.description = description
            issue.status = status_name
            issue.status_category = status_cat
            issue.priority = priority
            issue.assignee_name = assignee.get("displayName")
            issue.assignee_email = assignee.get("emailAddress")
            issue.reporter_name = reporter.get("displayName")
            issue.epic_key = parent.get("key")
            issue.sprint_name = sprint_name
            issue.labels = labels
            issue.components = components
            issue.issue_links = links
            issue.comments = comments
            issue.external_url = ext_url
            issue.external_updated_at = ext_updated
            issue.last_synced_at = synced_at

        # Mirror into shared ProjectTask and DevelopmentEvent layers
        task = self.db.scalar(
            select(ProjectTask).where(
                ProjectTask.project_id == project_id,
                ProjectTask.external_key == issue_key,
            )
        )
        mapped_task_status = _map_jira_status_to_task_status(status_cat, status_name)
        if task is None:
            task = ProjectTask(
                organization_id=organization_id,
                project_id=project_id,
                external_key=issue_key,
                title=summary[:255],
                description=description,
                status=mapped_task_status,
                assignee_email=assignee.get("emailAddress"),
            )
            self.db.add(task)
        else:
            task.title = summary[:255]
            task.description = description
            task.status = mapped_task_status
            task.assignee_email = assignee.get("emailAddress")

        ev = self.db.scalar(
            select(DevelopmentEvent).where(
                DevelopmentEvent.project_id == project_id,
                DevelopmentEvent.source_provider == "JIRA",
                DevelopmentEvent.event_type == "JIRA_ISSUE",
                DevelopmentEvent.external_id == issue_key,
            )
        )
        occurred_at = ext_updated or ext_created or synced_at
        if ev is None:
            ev = DevelopmentEvent(
                organization_id=organization_id,
                project_id=project_id,
                source_provider="JIRA",
                event_type="JIRA_ISSUE",
                external_id=issue_key,
                author_identifier=assignee.get("displayName") or reporter.get("displayName"),
                html_url=ext_url,
                title=f"[{issue_key}] {summary}"[:300],
                payload={
                    "issue_type": issue_type,
                    "status": status_name,
                    "priority": priority,
                    "epic_key": parent.get("key"),
                    "sprint": sprint_name,
                },
                occurred_at=occurred_at,
            )
            self.db.add(ev)
        else:
            ev.author_identifier = assignee.get("displayName") or reporter.get("displayName")
            ev.title = f"[{issue_key}] {summary}"[:300]
            ev.payload = {
                "issue_type": issue_type,
                "status": status_name,
                "priority": priority,
                "epic_key": parent.get("key"),
                "sprint": sprint_name,
            }
            ev.occurred_at = occurred_at

        self.db.flush()
        return issue

    def _sync_single_mapping(
        self,
        conn: JiraConnection,
        mapping: JiraProjectMapping,
        *,
        incremental: bool,
        user_id: UUID | None,
    ) -> JiraSyncResult:
        now = utcnow()
        mapping.last_sync_status = "SYNCING"
        self.db.flush()

        jql = f'project = "{mapping.jira_project_key}"'
        if incremental and mapping.last_synced_at:
            ts = mapping.last_synced_at.strftime("%Y-%m-%d %H:%M")
            jql += f' AND updated >= "{ts}"'
        jql += " ORDER BY updated DESC"

        try:
            token = self._get_valid_token(conn)
            raw_issues = self.client.search_issues(token, conn.cloud_id, jql=jql, max_results=50)
            for raw_issue in raw_issues:
                self.upsert_normalized_jira_issue(
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    conn=conn,
                    mapping=mapping,
                    raw_issue=raw_issue,
                    synced_at=now,
                )

            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
            mapping.last_sync_error = None
            conn.last_synced_at = now
            conn.last_sync_status = "SUCCESS"
            conn.last_error = None

            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="JIRA",
                sync_mode="INCREMENTAL" if incremental and mapping.last_synced_at else "MANUAL",
                status_val="SUCCESS",
                items_synced=len(raw_issues),
                details={"jira_project_key": mapping.jira_project_key},
                triggered_by_user_id=user_id,
            )
            self.audit.record_event(
                action="jira.issues_synced",
                entity_type="jira_project_mapping",
                entity_id=mapping.id,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                actor_type="USER" if user_id else "SYSTEM",
                actor_id=user_id,
                metadata={"jira_project_key": mapping.jira_project_key, "count": len(raw_issues)},
            )
            return JiraSyncResult(
                mapping_id=mapping.id,
                jira_project_key=mapping.jira_project_key,
                status="SUCCESS",
                issues_synced=len(raw_issues),
                synced_at=now,
            )
        except Exception as exc:
            err = str(exc)
            mapping.last_synced_at = now
            mapping.last_sync_status = "FAILED"
            mapping.last_sync_error = err[:1000]
            conn.last_sync_status = "FAILED"
            conn.last_error = err[:1000]
            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="JIRA",
                sync_mode="INCREMENTAL" if incremental else "MANUAL",
                status_val="FAILED",
                items_synced=0,
                error_message=err[:1000],
                triggered_by_user_id=user_id,
            )
            return JiraSyncResult(
                mapping_id=mapping.id,
                jira_project_key=mapping.jira_project_key,
                status="FAILED",
                issues_synced=0,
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
    ) -> list[JiraSyncResult]:
        stmt = select(JiraProjectMapping).where(
            JiraProjectMapping.organization_id == organization_id,
            JiraProjectMapping.project_id == project_id,
        )
        if mapping_id is not None:
            stmt = stmt.where(JiraProjectMapping.id == mapping_id)
        mappings = list(self.db.scalars(stmt).all())
        if not mappings:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No mapped Jira projects found for this REQSORA project.",
            )

        results: list[JiraSyncResult] = []
        for m in mappings:
            conn = self.db.get(JiraConnection, m.jira_connection_id)
            if conn is None or conn.status != "ACTIVE":
                results.append(
                    JiraSyncResult(
                        mapping_id=m.id,
                        jira_project_key=m.jira_project_key,
                        status="FAILED",
                        error="Jira connection is not active.",
                        synced_at=utcnow(),
                    )
                )
                continue
            results.append(
                self._sync_single_mapping(conn, m, incremental=incremental, user_id=user_id)
            )

        self.db.commit()
        return results

    def list_issues(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        issue_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[JiraIssueResponse]:
        stmt = select(JiraIssue).where(
            JiraIssue.organization_id == organization_id,
            JiraIssue.project_id == project_id,
        )
        count_stmt = select(func.count(JiraIssue.id)).where(
            JiraIssue.organization_id == organization_id,
            JiraIssue.project_id == project_id,
        )
        if search and search.strip():
            pat = f"%{search.strip()}%"
            cond = JiraIssue.issue_key.ilike(pat) | JiraIssue.summary.ilike(pat)
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if status_filter and status_filter.strip():
            stmt = stmt.where(JiraIssue.status == status_filter.strip())
            count_stmt = count_stmt.where(JiraIssue.status == status_filter.strip())
        if issue_type and issue_type.strip():
            stmt = stmt.where(JiraIssue.issue_type == issue_type.strip())
            count_stmt = count_stmt.where(JiraIssue.issue_type == issue_type.strip())

        total = int(self.db.scalar(count_stmt) or 0)
        rows = list(
            self.db.scalars(
                stmt.order_by(desc(JiraIssue.external_updated_at), desc(JiraIssue.updated_at))
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse(
            items=[JiraIssueResponse.model_validate(i) for i in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

