from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import Settings, get_settings


class JiraAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class JiraCloudClient:
    """Jira Cloud OAuth 2.0 (3LO) REST client."""

    SCOPES = "read:jira-work read:jira-user offline_access"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.auth_base = self.settings.JIRA_AUTH_BASE_URL.rstrip("/")
        self.api_base = self.settings.JIRA_API_BASE_URL.rstrip("/")

    def _require_oauth_config(self) -> tuple[str, str, str]:
        client_id = (self.settings.JIRA_CLIENT_ID or "").strip()
        client_secret = (self.settings.JIRA_CLIENT_SECRET or "").strip()
        redirect_uri = (
            self.settings.JIRA_REDIRECT_URI
            or f"{self.settings.FRONTEND_APP_URL.rstrip('/')}/app/integrations/jira/callback"
        )
        if not client_id or not client_secret:
            raise JiraAPIError(
                "Jira OAuth credentials (JIRA_CLIENT_ID and JIRA_CLIENT_SECRET) are not configured.",
                status_code=503,
            )
        return client_id, client_secret, redirect_uri

    def build_authorize_url(self, state: str) -> str:
        client_id, _, redirect_uri = self._require_oauth_config()
        params = urlencode(
            {
                "audience": "api.atlassian.com",
                "client_id": client_id,
                "scope": self.SCOPES,
                "redirect_uri": redirect_uri,
                "state": state,
                "response_type": "code",
                "prompt": "consent",
            }
        )
        return f"{self.auth_base}/authorize?{params}"

    def exchange_code(self, code: str) -> dict[str, Any]:
        client_id, client_secret, redirect_uri = self._require_oauth_config()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{self.auth_base}/oauth/token",
                    json={
                        "grant_type": "authorization_code",
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "redirect_uri": redirect_uri,
                    },
                )
        except httpx.RequestError as exc:
            raise JiraAPIError(f"Network error contacting Atlassian OAuth: {exc}") from exc

        if resp.status_code >= 400:
            raise JiraAPIError(f"Jira OAuth token exchange failed: {resp.text}", status_code=400)
        return resp.json()

    def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        client_id, client_secret, _ = self._require_oauth_config()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{self.auth_base}/oauth/token",
                    json={
                        "grant_type": "refresh_token",
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                    },
                )
        except httpx.RequestError as exc:
            raise JiraAPIError(f"Failed refreshing Jira token: {exc}") from exc

        if resp.status_code >= 400:
            raise JiraAPIError(f"Jira token refresh failed: {resp.text}", status_code=401)
        return resp.json()

    def _get(self, url: str, *, token: str, params: dict[str, Any] | None = None) -> Any:
        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.get(
                    url,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                    params=params,
                )
        except httpx.RequestError as exc:
            raise JiraAPIError(f"Network error calling Jira API: {exc}") from exc
        if resp.status_code >= 400:
            raise JiraAPIError(
                f"Jira API error {resp.status_code}: {resp.text[:300]}",
                status_code=502 if resp.status_code >= 500 else resp.status_code,
            )
        return resp.json()

    def get_accessible_resources(self, access_token: str) -> list[dict[str, Any]]:
        data = self._get(f"{self.api_base}/oauth/token/accessible-resources", token=access_token)
        return list(data or [])

    def list_projects(self, access_token: str, cloud_id: str) -> list[dict[str, Any]]:
        data = self._get(
            f"{self.api_base}/ex/jira/{cloud_id}/rest/api/3/project/search",
            token=access_token,
            params={"maxResults": 100},
        )
        return list((data or {}).get("values", []))

    def search_issues(
        self, access_token: str, cloud_id: str, *, jql: str, max_results: int = 50
    ) -> list[dict[str, Any]]:
        fields = [
            "summary",
            "description",
            "issuetype",
            "priority",
            "status",
            "assignee",
            "reporter",
            "labels",
            "components",
            "issuelinks",
            "comment",
            "parent",
            "created",
            "updated",
            "customfield_10020",
        ]
        data = self._get(
            f"{self.api_base}/ex/jira/{cloud_id}/rest/api/3/search/jql",
            token=access_token,
            params={
                "jql": jql,
                "maxResults": max_results,
                "fields": ",".join(fields),
            },
        )
        return list((data or {}).get("issues", []))
