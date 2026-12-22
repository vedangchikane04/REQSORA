from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.api.routes.github_integrations import get_github_client
from app.core.config import Settings, get_settings
from app.main import app as fastapi_app
from app.services.github_client import GitHubAPIError, GitHubAppClient
from tests.conftest import register_and_auth


def _generate_test_rsa_pem() -> str:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return pem_bytes.decode("utf-8")


class MockGitHubClient(GitHubAppClient):
    """Deterministic mock GitHub App API client for automated testing."""

    def __init__(self, *, fail_sync: bool = False) -> None:
        super().__init__(settings=Settings())
        self.fail_sync = fail_sync

    def get_installation(self, installation_id: int) -> dict[str, Any]:
        return {
            "id": installation_id,
            "account": {
                "login": "acme-engineering",
                "type": "Organization",
                "avatar_url": "https://avatars.githubusercontent.com/u/1?v=4",
            },
            "target_type": "Organization",
            "repository_selection": "selected",
            "permissions": {"contents": "read", "pull_requests": "read", "checks": "read"},
            "suspended_at": None,
        }

    def list_installation_repositories(self, installation_id: int) -> list[dict[str, Any]]:
        return [
            {
                "id": 1001,
                "name": "reqsora-api",
                "full_name": "acme-engineering/reqsora-api",
                "owner": {"login": "acme-engineering"},
                "default_branch": "main",
                "private": True,
                "archived": False,
                "html_url": "https://github.com/acme-engineering/reqsora-api",
                "description": "Core backend service",
                "language": "Python",
                "pushed_at": "2026-12-17T10:00:00Z",
            },
            {
                "id": 1002,
                "name": "reqsora-web",
                "full_name": "acme-engineering/reqsora-web",
                "owner": {"login": "acme-engineering"},
                "default_branch": "main",
                "private": False,
                "archived": False,
                "html_url": "https://github.com/acme-engineering/reqsora-web",
                "description": "Frontend portal",
                "language": "TypeScript",
                "pushed_at": "2026-12-17T11:00:00Z",
            },
        ]

    def get_repository(self, installation_id: int, owner: str, repo: str) -> dict[str, Any]:
        if self.fail_sync:
            raise GitHubAPIError("GitHub API rate limit exceeded", status_code=502)
        return {
            "id": 1001,
            "name": repo,
            "full_name": f"{owner}/{repo}",
            "default_branch": "main",
            "private": True,
            "archived": False,
            "language": "Python",
            "description": "Core backend service",
            "pushed_at": "2026-12-17T12:00:00Z",
        }

    def list_branches(
        self, installation_id: int, owner: str, repo: str, per_page: int = 50
    ) -> list[dict[str, Any]]:
        return [
            {"name": "main", "commit": {"sha": "abc111122223333444455556666777788889999"}, "protected": True},
            {"name": "feat/auth", "commit": {"sha": "def111122223333444455556666777788889999"}, "protected": False},
        ]

    def list_commits(
        self, installation_id: int, owner: str, repo: str, sha: str | None = None, per_page: int = 30
    ) -> list[dict[str, Any]]:
        return [
            {
                "sha": "abc111122223333444455556666777788889999",
                "html_url": f"https://github.com/{owner}/{repo}/commit/abc1111",
                "author": {"login": "alice-dev"},
                "commit": {
                    "message": "feat: enforce org RBAC on projects",
                    "author": {
                        "name": "Alice Dev",
                        "email": "alice@acme.io",
                        "date": "2026-12-17T09:30:00Z",
                    },
                },
            }
        ]

    def list_pull_requests(
        self, installation_id: int, owner: str, repo: str, state: str = "all", per_page: int = 30
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": 9001,
                "number": 42,
                "title": "Implement multi-tenant JWT guard",
                "state": "closed",
                "draft": False,
                "user": {"login": "alice-dev"},
                "base": {"ref": "main"},
                "head": {
                    "ref": "feat/auth",
                    "sha": "def111122223333444455556666777788889999",
                },
                "created_at": "2026-12-16T08:00:00Z",
                "closed_at": "2026-12-17T09:00:00Z",
                "merged_at": "2026-12-17T09:00:00Z",
                "html_url": f"https://github.com/{owner}/{repo}/pull/42",
            }
        ]

    def list_pull_request_reviews(
        self, installation_id: int, owner: str, repo: str, pull_number: int
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": 5001,
                "user": {"login": "bob-reviewer"},
                "state": "APPROVED",
                "body": "LGTM",
                "commit_id": "def111122223333444455556666777788889999",
                "html_url": f"https://github.com/{owner}/{repo}/pull/{pull_number}#pullrequestreview-5001",
                "submitted_at": "2026-12-17T08:50:00Z",
            }
        ]

    def list_check_runs(
        self, installation_id: int, owner: str, repo: str, ref: str
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": 7001 if ref.startswith("def") else 7002,
                "name": "pytest-ci",
                "head_sha": ref,
                "status": "completed",
                "conclusion": "success",
                "details_url": f"https://github.com/{owner}/{repo}/runs/7001",
                "started_at": "2026-12-17T08:40:00Z",
                "completed_at": "2026-12-17T08:42:00Z",
                "app": {"slug": "github-actions"},
            }
        ]


def test_github_app_jwt_signing() -> None:
    pem = _generate_test_rsa_pem()
    settings = Settings(
        GITHUB_APP_ID="123456",
        GITHUB_APP_SLUG="reqsora-dev",
        GITHUB_APP_PRIVATE_KEY=pem.replace("\n", "\\n"),
    )
    client = GitHubAppClient(settings=settings)
    token = client.generate_app_jwt()
    header = jwt.get_unverified_header(token)
    claims = jwt.decode(token, options={"verify_signature": False})
    assert header["alg"] == "RS256"
    assert claims["iss"] == "123456"
    assert claims["exp"] > claims["iat"]


def test_github_install_callback_sync_and_isolation(
    client: TestClient, monkeypatch
) -> None:
    pem = _generate_test_rsa_pem()
    monkeypatch.setenv("GITHUB_APP_ID", "998877")
    monkeypatch.setenv("GITHUB_APP_SLUG", "reqsora-test")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", pem)
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "super-secret-webhook")
    get_settings.cache_clear()

    fastapi_app.dependency_overrides[get_github_client] = lambda: MockGitHubClient()
    try:
        org_a_auth = register_and_auth(
            client, email="owner-a@acme.io", full_name="Owner A", organization_name="Acme Corp"
        )
        org_b_auth = register_and_auth(
            client, email="owner-b@globex.io", full_name="Owner B", organization_name="Globex Inc"
        )
        headers_a = {
            "Authorization": f"Bearer {org_a_auth['access_token']}",
            "X-Organization-ID": org_a_auth["organizations"][0]["organization_id"],
        }
        headers_b = {
            "Authorization": f"Bearer {org_b_auth['access_token']}",
            "X-Organization-ID": org_b_auth["organizations"][0]["organization_id"],
        }

        # 1. Check initial status (configured, not connected, no secret leaked)
        status_resp = client.get("/api/integrations/github/status", headers=headers_a)
        assert status_resp.status_code == 200
        status_json = status_resp.json()
        assert status_json["app_configured"] is True
        assert status_json["webhook_configured"] is True
        assert status_json["connected"] is False
        assert "private_key" not in status_resp.text.lower()
        assert "super-secret-webhook" not in status_resp.text

        # 2. Generate install URL
        url_resp = client.post("/api/integrations/github/install-url", headers=headers_a)
        assert url_resp.status_code == 200
        install_data = url_resp.json()
        assert install_data["install_url"].startswith(
            "https://github.com/apps/reqsora-test/installations/new?state="
        )
        state = install_data["state"]

        # 3. Cross-user / cross-org state mismatch rejected
        bad_cb = client.post(
            "/api/integrations/github/callback",
            headers=headers_b,
            json={"installation_id": 555001, "setup_action": "install", "state": state},
        )
        assert bad_cb.status_code == 403

        # 4. Complete installation callback for Org A
        cb_resp = client.post(
            "/api/integrations/github/callback",
            headers=headers_a,
            json={"installation_id": 555001, "setup_action": "install", "state": state},
        )
        assert cb_resp.status_code == 200, cb_resp.text
        cb_data = cb_resp.json()
        assert cb_data["installation"]["account_login"] == "acme-engineering"
        assert cb_data["installation"]["status"] == "ACTIVE"
        assert len(cb_data["repositories"]) == 2
        repo_id = cb_data["repositories"][0]["id"]

        # 5. Create project in Org A and Org B
        proj_a = client.post(
            "/api/projects",
            headers=headers_a,
            json={"name": "REQSORA Core", "status": "ACTIVE", "priority": "HIGH"},
        ).json()
        proj_b = client.post(
            "/api/projects",
            headers=headers_b,
            json={"name": "Globex Project", "status": "ACTIVE", "priority": "MEDIUM"},
        ).json()

        # 6. Org B cannot map Org A's repository
        cross_map = client.post(
            f"/api/projects/{proj_b['id']}/integrations/github/mappings",
            headers=headers_b,
            json={"github_repository_id": repo_id, "trigger_initial_sync": True},
        )
        assert cross_map.status_code == 404

        # 7. Map repository to Org A's project and verify initial sync
        map_resp = client.post(
            f"/api/projects/{proj_a['id']}/integrations/github/mappings",
            headers=headers_a,
            json={"github_repository_id": repo_id, "trigger_initial_sync": True},
        )
        assert map_resp.status_code == 201, map_resp.text
        map_json = map_resp.json()
        assert map_json["mapping"]["repository_full_name"] == "acme-engineering/reqsora-api"
        assert map_json["sync_result"]["status"] == "SUCCESS"
        assert map_json["sync_result"]["branches_synced"] == 2
        assert map_json["sync_result"]["commits_synced"] == 1
        assert map_json["sync_result"]["pull_requests_synced"] == 1
        assert map_json["sync_result"]["reviews_synced"] == 1
        assert map_json["sync_result"]["check_runs_synced"] == 2

        # 8. Re-sync is idempotent (no duplicate PRs or commits)
        resync = client.post(
            f"/api/projects/{proj_a['id']}/integrations/github/sync",
            headers=headers_a,
        )
        assert resync.status_code == 200
        activity = client.get(
            f"/api/projects/{proj_a['id']}/development-activity", headers=headers_a
        ).json()
        assert activity["summary"]["pull_request_count"] == 1
        assert activity["summary"]["merged_pr_count"] == 1
        assert activity["summary"]["commit_count"] == 1
        assert activity["summary"]["review_count"] == 1
        assert activity["summary"]["branch_count"] == 2
        assert activity["summary"]["check_run_count"] == 2
        assert activity["pull_requests"][0]["latest_review_state"] == "APPROVED"
        assert activity["pull_requests"][0]["ci_status"] == "SUCCESS"

        # 9. Org B sees zero repositories and cannot access Org A project activity
        repos_b = client.get("/api/integrations/github/repositories", headers=headers_b).json()
        assert repos_b == []
        forbidden_act = client.get(
            f"/api/projects/{proj_a['id']}/development-activity", headers=headers_b
        )
        assert forbidden_act.status_code == 403

        # 10. Disconnect installation
        del_resp = client.delete("/api/integrations/github/installation", headers=headers_a)
        assert del_resp.status_code == 200
        status_after = client.get("/api/integrations/github/status", headers=headers_a).json()
        assert status_after["connected"] is False
        assert status_after["installation"] is None
    finally:
        fastapi_app.dependency_overrides.pop(get_github_client, None)
        get_settings.cache_clear()


def test_sync_failure_records_error_state(client: TestClient, monkeypatch) -> None:
    pem = _generate_test_rsa_pem()
    monkeypatch.setenv("GITHUB_APP_ID", "998877")
    monkeypatch.setenv("GITHUB_APP_SLUG", "reqsora-test")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", pem)
    get_settings.cache_clear()

    fastapi_app.dependency_overrides[get_github_client] = lambda: MockGitHubClient(fail_sync=True)
    try:
        auth = register_and_auth(
            client, email="syncfail@acme.io", full_name="Owner", organization_name="Fail Test Org"
        )
        headers = {
            "Authorization": f"Bearer {auth['access_token']}",
            "X-Organization-ID": auth["organizations"][0]["organization_id"],
        }
        state = client.post("/api/integrations/github/install-url", headers=headers).json()["state"]
        cb = client.post(
            "/api/integrations/github/callback",
            headers=headers,
            json={"installation_id": 555002, "setup_action": "install", "state": state},
        ).json()
        repo_id = cb["repositories"][0]["id"]
        proj = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "Sync Fail Proj", "status": "ACTIVE", "priority": "MEDIUM"},
        ).json()

        map_resp = client.post(
            f"/api/projects/{proj['id']}/integrations/github/mappings",
            headers=headers,
            json={"github_repository_id": repo_id, "trigger_initial_sync": True},
        )
        assert map_resp.status_code == 201
        data = map_resp.json()
        assert data["sync_result"]["status"] == "FAILED"
        assert "rate limit" in data["sync_result"]["error"].lower()
        assert data["mapping"]["last_sync_status"] == "FAILED"
        assert data["mapping"]["last_sync_error"] is not None
    finally:
        fastapi_app.dependency_overrides.pop(get_github_client, None)
        get_settings.cache_clear()
