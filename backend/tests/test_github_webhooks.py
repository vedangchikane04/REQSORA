import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from app.api.routes.github_integrations import get_github_client
from app.core.config import get_settings
from app.main import app as fastapi_app
from tests.conftest import register_and_auth
from tests.test_github_integration import MockGitHubClient, _generate_test_rsa_pem


def _sign_payload(secret: str, raw_body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_webhook_signature_and_duplicate_prevention_and_event_persistence(
    client: TestClient, monkeypatch
) -> None:
    pem = _generate_test_rsa_pem()
    webhook_secret = "whsec_test_secret_12345"
    monkeypatch.setenv("GITHUB_APP_ID", "998877")
    monkeypatch.setenv("GITHUB_APP_SLUG", "reqsora-test")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", pem)
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", webhook_secret)
    get_settings.cache_clear()

    fastapi_app.dependency_overrides[get_github_client] = lambda: MockGitHubClient()
    try:
        auth = register_and_auth(
            client, email="webhook@acme.io", full_name="Owner", organization_name="Webhook Org"
        )
        headers = {
            "Authorization": f"Bearer {auth['access_token']}",
            "X-Organization-ID": auth["organizations"][0]["organization_id"],
        }
        state = client.post("/api/integrations/github/install-url", headers=headers).json()["state"]
        cb = client.post(
            "/api/integrations/github/callback",
            headers=headers,
            json={"installation_id": 777001, "setup_action": "install", "state": state},
        ).json()
        repo_id = cb["repositories"][0]["id"]
        proj = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "Webhook Project", "status": "ACTIVE", "priority": "HIGH"},
        ).json()
        client.post(
            f"/api/projects/{proj['id']}/integrations/github/mappings",
            headers=headers,
            json={"github_repository_id": repo_id, "trigger_initial_sync": False},
        )

        # 1. Invalid signature rejected
        push_payload = {
            "ref": "refs/heads/feat/webhook-test",
            "after": "999aaa1112223334445556667778889990001112",
            "deleted": False,
            "installation": {"id": 777001},
            "repository": {"id": 1001, "name": "reqsora-api", "full_name": "acme-engineering/reqsora-api"},
            "pusher": {"name": "alice-dev"},
            "commits": [
                {
                    "id": "999aaa1112223334445556667778889990001112",
                    "message": "feat: add webhook receiver",
                    "timestamp": "2026-12-17T13:00:00Z",
                    "url": "https://github.com/acme-engineering/reqsora-api/commit/999aaa1",
                    "author": {"username": "alice-dev", "email": "alice@acme.io"},
                    "added": ["webhooks.py"],
                    "modified": [],
                    "removed": [],
                }
            ],
        }
        raw_push = json.dumps(push_payload).encode("utf-8")

        bad_resp = client.post(
            "/api/webhooks/github",
            content=raw_push,
            headers={
                "Content-Type": "application/json",
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": "deliv-push-1",
                "X-Hub-Signature-256": "sha256=deadbeef",
            },
        )
        assert bad_resp.status_code == 401

        # 2. Valid signature accepted & persisted
        ok_resp = client.post(
            "/api/webhooks/github",
            content=raw_push,
            headers={
                "Content-Type": "application/json",
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": "deliv-push-1",
                "X-Hub-Signature-256": _sign_payload(webhook_secret, raw_push),
            },
        )
        assert ok_resp.status_code == 200, ok_resp.text
        assert ok_resp.json()["status"] == "processed"
        assert ok_resp.json()["processed"] is True

        # 3. Duplicate delivery prevented
        dup_resp = client.post(
            "/api/webhooks/github",
            content=raw_push,
            headers={
                "Content-Type": "application/json",
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": "deliv-push-1",
                "X-Hub-Signature-256": _sign_payload(webhook_secret, raw_push),
            },
        )
        assert dup_resp.status_code == 200
        assert dup_resp.json()["status"] == "duplicate"
        assert dup_resp.json()["processed"] is False

        # 4. Pull Request + Review + Check Run webhooks
        pr_payload = {
            "action": "opened",
            "installation": {"id": 777001},
            "repository": {"id": 1001, "name": "reqsora-api", "full_name": "acme-engineering/reqsora-api"},
            "pull_request": {
                "id": 8801,
                "number": 77,
                "title": "Add webhook verification",
                "state": "open",
                "draft": False,
                "user": {"login": "alice-dev"},
                "base": {"ref": "main"},
                "head": {"ref": "feat/webhook-test", "sha": "999aaa1112223334445556667778889990001112"},
                "created_at": "2026-12-17T13:05:00Z",
                "updated_at": "2026-12-17T13:05:00Z",
                "html_url": "https://github.com/acme-engineering/reqsora-api/pull/77",
            },
        }
        raw_pr = json.dumps(pr_payload).encode("utf-8")
        assert (
            client.post(
                "/api/webhooks/github",
                content=raw_pr,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "pull_request",
                    "X-GitHub-Delivery": "deliv-pr-1",
                    "X-Hub-Signature-256": _sign_payload(webhook_secret, raw_pr),
                },
            ).status_code
            == 200
        )

        review_payload = {
            "action": "submitted",
            "installation": {"id": 777001},
            "repository": {"id": 1001, "name": "reqsora-api", "full_name": "acme-engineering/reqsora-api"},
            "pull_request": pr_payload["pull_request"],
            "review": {
                "id": 6601,
                "user": {"login": "carol-lead"},
                "state": "APPROVED",
                "body": "Looks solid",
                "commit_id": "999aaa1112223334445556667778889990001112",
                "html_url": "https://github.com/acme-engineering/reqsora-api/pull/77#pullrequestreview-6601",
                "submitted_at": "2026-12-17T13:10:00Z",
            },
        }
        raw_rev = json.dumps(review_payload).encode("utf-8")
        assert (
            client.post(
                "/api/webhooks/github",
                content=raw_rev,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "pull_request_review",
                    "X-GitHub-Delivery": "deliv-rev-1",
                    "X-Hub-Signature-256": _sign_payload(webhook_secret, raw_rev),
                },
            ).status_code
            == 200
        )

        check_payload = {
            "action": "completed",
            "installation": {"id": 777001},
            "repository": {"id": 1001, "name": "reqsora-api", "full_name": "acme-engineering/reqsora-api"},
            "check_run": {
                "id": 4401,
                "name": "backend-tests",
                "head_sha": "999aaa1112223334445556667778889990001112",
                "status": "completed",
                "conclusion": "success",
                "details_url": "https://github.com/acme-engineering/reqsora-api/runs/4401",
                "started_at": "2026-12-17T13:06:00Z",
                "completed_at": "2026-12-17T13:08:00Z",
                "check_suite": {"head_branch": "feat/webhook-test"},
                "pull_requests": [{"number": 77}],
                "app": {"slug": "github-actions"},
            },
        }
        raw_check = json.dumps(check_payload).encode("utf-8")
        assert (
            client.post(
                "/api/webhooks/github",
                content=raw_check,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "check_run",
                    "X-GitHub-Delivery": "deliv-chk-1",
                    "X-Hub-Signature-256": _sign_payload(webhook_secret, raw_check),
                },
            ).status_code
            == 200
        )

        # Verify normalized evidence persisted in project development activity
        act = client.get(
            f"/api/projects/{proj['id']}/development-activity", headers=headers
        ).json()
        assert act["summary"]["commit_count"] == 1
        assert act["summary"]["pull_request_count"] == 1
        assert act["summary"]["review_count"] == 1
        assert act["summary"]["check_run_count"] == 1
        assert act["summary"]["branch_count"] == 1
        assert act["pull_requests"][0]["external_pr_number"] == 77
        assert act["pull_requests"][0]["latest_review_state"] == "APPROVED"
        assert act["pull_requests"][0]["ci_status"] == "SUCCESS"
        assert act["events"]["total"] == 4
    finally:
        fastapi_app.dependency_overrides.pop(get_github_client, None)
        get_settings.cache_clear()
