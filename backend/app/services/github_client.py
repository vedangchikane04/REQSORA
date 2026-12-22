from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import jwt

from app.core.config import Settings, get_settings

GITHUB_API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "REQSORA-GitHubApp/1.0",
}


class GitHubAPIError(Exception):
    """Raised when a GitHub API request fails or configuration is incomplete."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GitHubAppClient:
    """Thin, stateless-credential GitHub App REST client using short-lived RS256 JWTs."""

    # In-memory short-lived installation token cache: {installation_id: (token, expires_at)}
    _token_cache: dict[int, tuple[str, datetime]] = {}

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.base_url = self.settings.GITHUB_API_BASE_URL.rstrip("/")

    def _require_app_credentials(self) -> tuple[str, str]:
        app_id = (self.settings.GITHUB_APP_ID or "").strip()
        private_key = self.settings.get_github_private_key()
        if not app_id or not private_key:
            raise GitHubAPIError(
                "GitHub App credentials (GITHUB_APP_ID and GITHUB_APP_PRIVATE_KEY) are not configured.",
                status_code=503,
            )
        return app_id, private_key

    def generate_app_jwt(self) -> str:
        """Create a short-lived RS256 JWT signed with the GitHub App private key."""
        app_id, private_key = self._require_app_credentials()
        now = datetime.now(timezone.utc)
        payload = {
            "iat": int((now - timedelta(seconds=60)).timestamp()),
            "exp": int((now + timedelta(minutes=9)).timestamp()),
            "iss": app_id,
        }
        try:
            return jwt.encode(payload, private_key, algorithm="RS256")
        except Exception as exc:
            raise GitHubAPIError(
                f"Failed to sign GitHub App JWT with configured private key: {exc}",
                status_code=500,
            ) from exc

    def _request(
        self,
        method: str,
        path_or_url: str,
        *,
        token: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        url = (
            path_or_url
            if path_or_url.startswith("http")
            else f"{self.base_url}/{path_or_url.lstrip('/')}"
        )
        headers = {**GITHUB_API_HEADERS, "Authorization": f"Bearer {token}"}
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.request(
                    method, url, headers=headers, params=params, json=json_body
                )
        except httpx.RequestError as exc:
            raise GitHubAPIError(f"Network error contacting GitHub API: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            detail = response.text
            try:
                body = response.json()
                detail = body.get("message") or detail
            except Exception:
                pass
            raise GitHubAPIError(
                f"GitHub API returned {response.status_code}: {detail}",
                status_code=502 if response.status_code >= 500 else response.status_code,
            )

        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def get_installation(self, installation_id: int) -> dict[str, Any]:
        app_jwt = self.generate_app_jwt()
        return self._request("GET", f"/app/installations/{installation_id}", token=app_jwt)

    def create_installation_token(self, installation_id: int) -> str:
        cached = self._token_cache.get(installation_id)
        now = datetime.now(timezone.utc)
        if cached is not None:
            token, expires_at = cached
            if expires_at - timedelta(minutes=5) > now:
                return token

        app_jwt = self.generate_app_jwt()
        data = self._request(
            "POST",
            f"/app/installations/{installation_id}/access_tokens",
            token=app_jwt,
        )
        token = data["token"]
        expires_raw = data.get("expires_at")
        if expires_raw:
            expires_at = datetime.fromisoformat(expires_raw.replace("Z", "+00:00"))
        else:
            expires_at = now + timedelta(minutes=55)
        self._token_cache[installation_id] = (token, expires_at)
        return token

    def exchange_oauth_code(self, code: str) -> str:
        client_id = (self.settings.GITHUB_CLIENT_ID or "").strip()
        client_secret = (self.settings.GITHUB_CLIENT_SECRET or "").strip()
        if not client_id or not client_secret:
            raise GitHubAPIError(
                "GitHub OAuth client credentials are not configured.",
                status_code=503,
            )
        try:
            with httpx.Client(timeout=15.0) as client:
                response = client.post(
                    "https://github.com/login/oauth/access_token",
                    headers={"Accept": "application/json"},
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                    },
                )
        except httpx.RequestError as exc:
            raise GitHubAPIError(f"Failed to exchange GitHub OAuth code: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            raise GitHubAPIError("GitHub OAuth token exchange failed.", status_code=400)
        data = response.json()
        access_token = data.get("access_token")
        if not access_token:
            raise GitHubAPIError(
                data.get("error_description") or "GitHub OAuth did not return an access token.",
                status_code=400,
            )
        return access_token

    def list_user_installations(self, user_access_token: str) -> list[dict[str, Any]]:
        data = self._request(
            "GET",
            "/user/installations",
            token=user_access_token,
            params={"per_page": 100},
        )
        return list((data or {}).get("installations", []))

    def list_installation_repositories(self, installation_id: int) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        repos: list[dict[str, Any]] = []
        for page in range(1, 6):
            data = self._request(
                "GET",
                "/installation/repositories",
                token=token,
                params={"per_page": 100, "page": page},
            )
            batch = list((data or {}).get("repositories", []))
            repos.extend(batch)
            if len(batch) < 100:
                break
        return repos

    def get_repository(self, installation_id: int, owner: str, repo: str) -> dict[str, Any]:
        token = self.create_installation_token(installation_id)
        return self._request("GET", f"/repos/{owner}/{repo}", token=token)

    def list_branches(
        self, installation_id: int, owner: str, repo: str, per_page: int = 50
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        data = self._request(
            "GET",
            f"/repos/{owner}/{repo}/branches",
            token=token,
            params={"per_page": per_page},
        )
        return list(data or [])

    def list_commits(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        sha: str | None = None,
        per_page: int = 30,
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        params: dict[str, Any] = {"per_page": per_page}
        if sha:
            params["sha"] = sha
        data = self._request("GET", f"/repos/{owner}/{repo}/commits", token=token, params=params)
        return list(data or [])

    def list_pull_requests(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        state: str = "all",
        per_page: int = 30,
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        data = self._request(
            "GET",
            f"/repos/{owner}/{repo}/pulls",
            token=token,
            params={"state": state, "sort": "updated", "direction": "desc", "per_page": per_page},
        )
        return list(data or [])

    def list_pull_request_reviews(
        self, installation_id: int, owner: str, repo: str, pull_number: int
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        data = self._request(
            "GET",
            f"/repos/{owner}/{repo}/pulls/{pull_number}/reviews",
            token=token,
            params={"per_page": 30},
        )
        return list(data or [])

    def list_check_runs(
        self, installation_id: int, owner: str, repo: str, ref: str
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        data = self._request(
            "GET",
            f"/repos/{owner}/{repo}/commits/{ref}/check-runs",
            token=token,
            params={"per_page": 30},
        )
        return list((data or {}).get("check_runs", []))

    def list_commit_statuses(
        self, installation_id: int, owner: str, repo: str, ref: str
    ) -> list[dict[str, Any]]:
        token = self.create_installation_token(installation_id)
        data = self._request(
            "GET",
            f"/repos/{owner}/{repo}/commits/{ref}/statuses",
            token=token,
            params={"per_page": 30},
        )
        return list(data or [])
