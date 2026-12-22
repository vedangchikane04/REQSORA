from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import Settings, get_settings


class SlackAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class SlackAPIClient:
    """Slack OAuth v2 and Web API client."""

    BOT_SCOPES = "channels:read,channels:history,groups:read,groups:history,users:read"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.api_base = self.settings.SLACK_API_BASE_URL.rstrip("/")

    def _require_oauth_config(self) -> tuple[str, str, str]:
        client_id = (self.settings.SLACK_CLIENT_ID or "").strip()
        client_secret = (self.settings.SLACK_CLIENT_SECRET or "").strip()
        redirect_uri = (
            self.settings.SLACK_REDIRECT_URI
            or f"{self.settings.FRONTEND_APP_URL.rstrip('/')}/app/integrations/slack/callback"
        )
        if not client_id or not client_secret:
            raise SlackAPIError(
                "Slack OAuth credentials (SLACK_CLIENT_ID and SLACK_CLIENT_SECRET) are not configured.",
                status_code=503,
            )
        return client_id, client_secret, redirect_uri

    def build_authorize_url(self, state: str) -> str:
        client_id, _, redirect_uri = self._require_oauth_config()
        params = urlencode(
            {
                "client_id": client_id,
                "scope": self.BOT_SCOPES,
                "redirect_uri": redirect_uri,
                "state": state,
            }
        )
        return f"https://slack.com/oauth/v2/authorize?{params}"

    def exchange_code(self, code: str) -> dict[str, Any]:
        client_id, client_secret, redirect_uri = self._require_oauth_config()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{self.api_base}/oauth.v2.access",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "redirect_uri": redirect_uri,
                    },
                )
        except httpx.RequestError as exc:
            raise SlackAPIError(f"Network error contacting Slack OAuth: {exc}") from exc

        data = resp.json()
        if resp.status_code >= 400 or not data.get("ok"):
            raise SlackAPIError(
                f"Slack OAuth exchange failed: {data.get('error') or resp.text}",
                status_code=400,
            )
        return data

    def _call(
        self, method: str, endpoint: str, *, bot_token: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.request(
                    method,
                    f"{self.api_base}/{endpoint.lstrip('/')}",
                    headers={"Authorization": f"Bearer {bot_token}"},
                    params=params,
                )
        except httpx.RequestError as exc:
            raise SlackAPIError(f"Network error calling Slack API: {exc}") from exc

        data = resp.json()
        if resp.status_code >= 400 or not data.get("ok"):
            err = data.get("error") or resp.text
            code = 403 if err in {"missing_scope", "not_in_channel", "channel_not_found"} else 502
            raise SlackAPIError(f"Slack API error ({endpoint}): {err}", status_code=code)
        return data

    def list_channels(self, bot_token: str) -> list[dict[str, Any]]:
        data = self._call(
            "GET",
            "/conversations.list",
            bot_token=bot_token,
            params={"types": "public_channel,private_channel", "exclude_archived": "true", "limit": 200},
        )
        return list(data.get("channels") or [])

    def get_channel_history(
        self, bot_token: str, channel_id: str, *, oldest: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"channel": channel_id, "limit": limit}
        if oldest:
            params["oldest"] = oldest
        data = self._call("GET", "/conversations.history", bot_token=bot_token, params=params)
        return list(data.get("messages") or [])

    def get_thread_replies(
        self, bot_token: str, channel_id: str, thread_ts: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        data = self._call(
            "GET",
            "/conversations.replies",
            bot_token=bot_token,
            params={"channel": channel_id, "ts": thread_ts, "limit": limit},
        )
        return list(data.get("messages") or [])

    def get_user_name(self, bot_token: str, user_id: str) -> str | None:
        try:
            data = self._call("GET", "/users.info", bot_token=bot_token, params={"user": user_id})
            user_obj = data.get("user") or {}
            profile = user_obj.get("profile") or {}
            return profile.get("display_name") or profile.get("real_name") or user_obj.get("name")
        except SlackAPIError:
            return None
