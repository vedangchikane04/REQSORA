import hashlib
import hmac
import json
import time
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.google_drive_integrations import get_google_drive_client
from app.api.routes.jira_integrations import get_jira_client
from app.api.routes.slack_integrations import get_slack_client
from app.core.config import Settings, get_settings
from app.main import app as fastapi_app
from app.models.documents import Document, GoogleDriveConnection
from app.models.jira import JiraConnection
from app.models.slack import SlackMessage, SlackWorkspace
from app.services.google_drive_client import GoogleDriveClient
from app.services.jira_client import JiraCloudClient
from app.services.slack_client import SlackAPIClient
from tests.conftest import register_and_auth


class MockJiraClient(JiraCloudClient):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings=settings or get_settings())

    def exchange_code(self, code: str) -> dict[str, Any]:
        return {
            "access_token": "jira-secret-access-token-123",
            "refresh_token": "jira-secret-refresh-token-456",
            "expires_in": 3600,
            "scope": "read:jira-work offline_access",
        }

    def get_accessible_resources(self, access_token: str) -> list[dict[str, Any]]:
        return [
            {
                "id": "cloud-site-001",
                "url": "https://acme-delivery.atlassian.net",
                "name": "Acme Delivery Jira",
                "scopes": ["read:jira-work"],
            }
        ]

    def list_projects(self, access_token: str, cloud_id: str) -> list[dict[str, Any]]:
        return [{"id": "10010", "key": "REQS", "name": "REQSORA Core", "projectTypeKey": "software"}]

    def search_issues(
        self, access_token: str, cloud_id: str, *, jql: str, max_results: int = 50
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": "jira-iss-1",
                "key": "REQS-101",
                "fields": {
                    "summary": "Implement REQ-101 SAML SSO login",
                    "description": {"type": "doc", "content": []},
                    "issuetype": {"name": "Story"},
                    "priority": {"name": "High"},
                    "status": {"name": "In Progress", "statusCategory": {"name": "In Progress"}},
                    "assignee": {"displayName": "Jane Dev"},
                    "reporter": {"displayName": "PM Lead"},
                    "labels": ["auth", "REQ-101"],
                    "components": [{"name": "identity"}],
                    "issuelinks": [],
                    "comment": {"comments": [{"author": {"displayName": "PM"}, "body": "Verify MFA"}]},
                    "created": "2026-12-10T10:00:00.000+0000",
                    "updated": "2026-12-18T10:00:00.000+0000",
                },
            }
        ]


class MockSlackClient(SlackAPIClient):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings=settings or get_settings())

    def exchange_code(self, code: str) -> dict[str, Any]:
        return {
            "ok": True,
            "access_token": "xoxb-secret-slack-bot-token",
            "scope": "channels:read,channels:history",
            "bot_user_id": "U_BOT_1",
            "team": {"id": "T_ACME_01", "name": "Acme Workspace"},
        }

    def list_channels(self, bot_token: str) -> list[dict[str, Any]]:
        return [
            {"id": "C_PROJ_01", "name": "proj-reqsora", "is_private": False, "is_member": True, "num_members": 12}
        ]

    def get_channel_history(
        self, bot_token: str, channel_id: str, *, oldest: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        return [
            {
                "ts": "1734500000.000100",
                "user": "U_CLIENT_1",
                "text": "Client asked if we can add an extra CSV export tab for REQ-101",
                "reply_count": 1,
                "reactions": [{"name": "eyes", "count": 2}],
            }
        ]

    def get_thread_replies(
        self, bot_token: str, channel_id: str, thread_ts: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        return [
            {
                "ts": "1734500000.000100",
                "user": "U_CLIENT_1",
                "text": "Client asked if we can add an extra CSV export tab for REQ-101",
            },
            {
                "ts": "1734500100.000200",
                "user": "U_PM_1",
                "text": "Let us log a formal change request before promising timeline.",
            },
        ]

    def get_user_name(self, bot_token: str, user_id: str) -> str | None:
        return {"U_CLIENT_1": "Client Stakeholder", "U_PM_1": "PM Alice"}.get(user_id, user_id)


class MockDriveClient(GoogleDriveClient):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings=settings or get_settings())

    def exchange_code(self, code: str) -> dict[str, Any]:
        return {
            "access_token": "google-secret-access-token",
            "refresh_token": "google-secret-refresh-token",
            "expires_in": 3600,
            "scope": "https://www.googleapis.com/auth/drive.readonly",
        }

    def get_user_email(self, access_token: str) -> str:
        return "drive-sync@acme.io"

    def list_folders(self, access_token: str) -> list[dict[str, Any]]:
        return [
            {
                "id": "folder-sow-1",
                "name": "REQSORA SOW & Specs",
                "modifiedTime": "2026-12-18T08:00:00Z",
                "webViewLink": "https://drive.google.com/drive/folders/folder-sow-1",
            }
        ]

    def list_folder_files(self, access_token: str, folder_id: str) -> list[dict[str, Any]]:
        return [
            {
                "id": "drive-file-1",
                "name": "Master Statement of Work.txt",
                "mimeType": "text/plain",
                "size": "512",
                "modifiedTime": "2026-12-18T08:30:00Z",
                "webViewLink": "https://drive.google.com/file/d/drive-file-1/view",
            }
        ]

    def download_file_bytes(
        self, access_token: str, file_id: str, mime_type: str | None, filename: str
    ) -> tuple[bytes, str, str]:
        content = (
            b"# Statement of Work\n\n"
            b"Section 1: Authentication Requirements\n"
            b"REQ-101: The system shall enforce SSO SAML login with MFA verification.\n"
        )
        return content, filename, "text/plain"


def _configure_env(monkeypatch) -> None:
    monkeypatch.setenv("JIRA_CLIENT_ID", "jira-cid")
    monkeypatch.setenv("JIRA_CLIENT_SECRET", "jira-csecret")
    monkeypatch.setenv("JIRA_WEBHOOK_SECRET", "jira-wh-secret")
    monkeypatch.setenv("SLACK_CLIENT_ID", "slack-cid")
    monkeypatch.setenv("SLACK_CLIENT_SECRET", "slack-csecret")
    monkeypatch.setenv("SLACK_SIGNING_SECRET", "slack-signing-secret")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "google-cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "google-csecret")
    monkeypatch.setenv("GOOGLE_DRIVE_WEBHOOK_TOKEN", "drive-channel-token")
    get_settings.cache_clear()


def test_jira_oauth_encryption_sync_webhook_and_isolation(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    _configure_env(monkeypatch)
    fastapi_app.dependency_overrides[get_jira_client] = lambda: MockJiraClient()
    try:
        org_a = register_and_auth(client, email="jira-a@acme.io", organization_name="Org A")
        org_b = register_and_auth(client, email="jira-b@acme.io", organization_name="Org B")
        org_a_id = org_a["organizations"][0]["organization_id"]
        headers_a = {"Authorization": f"Bearer {org_a['access_token']}", "X-Organization-ID": org_a_id}
        headers_b = {
            "Authorization": f"Bearer {org_b['access_token']}",
            "X-Organization-ID": org_b["organizations"][0]["organization_id"],
        }

        proj_a = client.post("/api/projects", headers=headers_a, json={"name": "Jira Project"}).json()

        url_resp = client.post("/api/integrations/jira/oauth-url", headers=headers_a)
        assert url_resp.status_code == 200
        state = url_resp.json()["state"]

        cb = client.post(
            "/api/integrations/jira/callback",
            headers=headers_a,
            json={"code": "auth-code-123", "state": state},
        )
        assert cb.status_code == 200, cb.text
        conn = cb.json()[0]
        assert conn["site_name"] == "Acme Delivery Jira"
        # Ensure secrets never leak to API response
        assert "access_token" not in json.dumps(conn)
        assert "jira-secret-access-token-123" not in json.dumps(conn)

        # Ensure DB stored ciphertext, not plaintext
        from uuid import UUID

        db_conn = db_session.scalar(
            select(JiraConnection).where(JiraConnection.organization_id == UUID(org_a_id))
        )
        assert db_conn is not None
        assert db_conn.access_token_enc != "jira-secret-access-token-123"

        # Map project & verify initial sync persisted issue
        map_resp = client.post(
            f"/api/projects/{proj_a['id']}/integrations/jira/mappings",
            headers=headers_a,
            json={
                "jira_connection_id": conn["id"],
                "jira_project_key": "REQS",
                "jira_project_name": "REQSORA Core",
                "trigger_initial_sync": True,
            },
        )
        assert map_resp.status_code == 201, map_resp.text
        assert map_resp.json()["sync_result"]["issues_synced"] == 1

        # Cross-org isolation: Org B cannot list Org A's Jira connections or project issues
        assert client.get(f"/api/integrations/jira/connections/{conn['id']}/projects", headers=headers_b).status_code == 404
        assert client.get(f"/api/projects/{proj_a['id']}/integrations/jira/issues", headers=headers_b).status_code in {403, 404}

        # Signed Jira webhook & deduplication
        wh_body = json.dumps(
            {
                "webhookEvent": "jira:issue_updated",
                "timestamp": 1734500500,
                "issue": {
                    "id": "jira-iss-2",
                    "key": "REQS-102",
                    "fields": {
                        "summary": "Webhook updated ticket",
                        "issuetype": {"name": "Bug"},
                        "status": {"name": "Done", "statusCategory": {"name": "Done"}},
                        "project": {"key": "REQS"},
                    },
                },
            }
        ).encode("utf-8")
        sig = "sha256=" + hmac.new(b"jira-wh-secret", wh_body, hashlib.sha256).hexdigest()

        bad_wh = client.post(
            "/api/webhooks/jira",
            content=wh_body,
            headers={"X-Hub-Signature": "sha256=invalid", "X-Atlassian-Webhook-Identifier": "deliv-j-1"},
        )
        assert bad_wh.status_code == 401

        ok_wh = client.post(
            "/api/webhooks/jira",
            content=wh_body,
            headers={"X-Hub-Signature": sig, "X-Atlassian-Webhook-Identifier": "deliv-j-1"},
        )
        assert ok_wh.status_code == 200
        assert ok_wh.json()["processed"] is True
        assert ok_wh.json()["projects_updated"] == 1

        dup_wh = client.post(
            "/api/webhooks/jira",
            content=wh_body,
            headers={"X-Hub-Signature": sig, "X-Atlassian-Webhook-Identifier": "deliv-j-1"},
        )
        assert dup_wh.status_code == 200
        assert dup_wh.json()["status"] == "duplicate"
    finally:
        fastapi_app.dependency_overrides.pop(get_jira_client, None)
        get_settings.cache_clear()


def test_slack_oauth_sync_webhook_and_non_approval_policy(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    _configure_env(monkeypatch)
    fastapi_app.dependency_overrides[get_slack_client] = lambda: MockSlackClient()
    try:
        org_a = register_and_auth(client, email="slack-a@acme.io", organization_name="Slack Corp")
        headers_a = {
            "Authorization": f"Bearer {org_a['access_token']}",
            "X-Organization-ID": org_a["organizations"][0]["organization_id"],
        }
        proj = client.post("/api/projects", headers=headers_a, json={"name": "Slack Project"}).json()
        req = client.post(
            f"/api/projects/{proj['id']}/requirements",
            headers=headers_a,
            json={"requirement_code": "REQ-101", "title": "SSO Auth", "priority": "HIGH"},
        ).json()

        state = client.post("/api/integrations/slack/oauth-url", headers=headers_a).json()["state"]
        ws_resp = client.post(
            "/api/integrations/slack/callback",
            headers=headers_a,
            json={"code": "slack-code-1", "state": state},
        )
        assert ws_resp.status_code == 200
        ws_data = ws_resp.json()
        assert "xoxb-secret" not in json.dumps(ws_data)

        db_ws = db_session.scalar(select(SlackWorkspace).where(SlackWorkspace.team_id == "T_ACME_01"))
        assert db_ws is not None and db_ws.bot_token_enc != "xoxb-secret-slack-bot-token"

        map_resp = client.post(
            f"/api/projects/{proj['id']}/integrations/slack/mappings",
            headers=headers_a,
            json={
                "slack_workspace_id": ws_data["id"],
                "channel_id": "C_PROJ_01",
                "channel_name": "proj-reqsora",
                "trigger_initial_sync": True,
            },
        )
        assert map_resp.status_code == 201
        assert map_resp.json()["sync_result"]["messages_synced"] == 2  # root + thread reply

        # Requirement approval must stay DRAFT even when Slack discussions exist
        req_check = client.get(f"/api/requirements/{req['id']}", headers=headers_a).json()
        assert req_check["approval_status"] == "DRAFT"

        # Signed Slack Events API webhook + deduplication
        ts = str(int(time.time()))
        ev_body = json.dumps(
            {
                "type": "event_callback",
                "event_id": "EvSlack001",
                "team_id": "T_ACME_01",
                "event": {"type": "message", "channel": "C_PROJ_01", "ts": "1734500999.000100", "text": "Approved in chat!"},
            }
        ).encode("utf-8")
        slack_sig = "v0=" + hmac.new(
            b"slack-signing-secret", f"v0:{ts}:{ev_body.decode('utf-8')}".encode("utf-8"), hashlib.sha256
        ).hexdigest()

        ok_ev = client.post(
            "/api/webhooks/slack",
            content=ev_body,
            headers={"X-Slack-Request-Timestamp": ts, "X-Slack-Signature": slack_sig},
        )
        assert ok_ev.status_code == 200
        assert ok_ev.json()["messages_ingested"] == 1

        dup_ev = client.post(
            "/api/webhooks/slack",
            content=ev_body,
            headers={"X-Slack-Request-Timestamp": ts, "X-Slack-Signature": slack_sig},
        )
        assert dup_ev.status_code == 200
        assert dup_ev.json()["status"] == "duplicate"

        msgs = list(db_session.scalars(select(SlackMessage)).all())
        assert len(msgs) == 3
    finally:
        fastapi_app.dependency_overrides.pop(get_slack_client, None)
        get_settings.cache_clear()


def test_google_drive_oauth_sync_into_documents_and_webhook(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    _configure_env(monkeypatch)
    fastapi_app.dependency_overrides[get_google_drive_client] = lambda: MockDriveClient()
    try:
        org = register_and_auth(client, email="drive-a@acme.io", organization_name="Drive Corp")
        headers = {
            "Authorization": f"Bearer {org['access_token']}",
            "X-Organization-ID": org["organizations"][0]["organization_id"],
        }
        proj = client.post("/api/projects", headers=headers, json={"name": "Drive Project"}).json()

        state = client.post("/api/integrations/google-drive/oauth-url", headers=headers).json()["state"]
        cb = client.post(
            "/api/integrations/google-drive/callback",
            headers=headers,
            json={"code": "drive-code-1", "state": state},
        )
        assert cb.status_code == 200
        assert cb.json()["google_account_email"] == "drive-sync@acme.io"

        db_conn = db_session.scalar(select(GoogleDriveConnection))
        assert db_conn is not None and db_conn.access_token_enc != "google-secret-access-token"

        map_resp = client.post(
            f"/api/projects/{proj['id']}/integrations/google-drive/mappings",
            headers=headers,
            json={
                "drive_folder_id": "folder-sow-1",
                "folder_name": "REQSORA SOW & Specs",
                "trigger_initial_sync": True,
            },
        )
        assert map_resp.status_code == 201, map_resp.text
        assert map_resp.json()["sync_result"]["files_processed"] == 1

        docs = client.get(f"/api/projects/{proj['id']}/documents", headers=headers).json()
        assert len(docs) == 1
        assert docs[0]["source_type"] == "GOOGLE_DRIVE"
        assert docs[0]["processing_status"] == "COMPLETED"
        assert docs[0]["document_type"] == "SOW"

        # Drive webhook validation & dedup
        bad_hook = client.post(
            "/api/webhooks/google-drive",
            headers={"X-Goog-Channel-Token": "wrong", "X-Goog-Channel-ID": "ch-1", "X-Goog-Message-Number": "1"},
        )
        assert bad_hook.status_code == 401

        ok_hook = client.post(
            "/api/webhooks/google-drive",
            headers={
                "X-Goog-Channel-Token": "drive-channel-token",
                "X-Goog-Channel-ID": "ch-1",
                "X-Goog-Message-Number": "1",
                "X-Goog-Resource-State": "update",
            },
        )
        assert ok_hook.status_code == 200
        assert ok_hook.json()["processed"] is True

        dup_hook = client.post(
            "/api/webhooks/google-drive",
            headers={
                "X-Goog-Channel-Token": "drive-channel-token",
                "X-Goog-Channel-ID": "ch-1",
                "X-Goog-Message-Number": "1",
                "X-Goog-Resource-State": "update",
            },
        )
        assert dup_hook.status_code == 200
        assert dup_hook.json()["status"] == "duplicate"
    finally:
        fastapi_app.dependency_overrides.pop(get_google_drive_client, None)
        get_settings.cache_clear()
