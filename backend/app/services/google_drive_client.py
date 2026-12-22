from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import Settings, get_settings


class GoogleDriveAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GoogleDriveClient:
    """Google Drive OAuth 2.0 & Drive v3 REST API client."""

    SCOPES = (
        "https://www.googleapis.com/auth/drive.readonly "
        "https://www.googleapis.com/auth/userinfo.email"
    )

    EXPORT_MIME_MAP = {
        "application/vnd.google-apps.document": (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".docx",
        ),
        "application/vnd.google-apps.spreadsheet": (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".xlsx",
        ),
    }

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.api_base = self.settings.GOOGLE_API_BASE_URL.rstrip("/")

    def _require_oauth_config(self) -> tuple[str, str, str]:
        client_id = (self.settings.GOOGLE_CLIENT_ID or "").strip()
        client_secret = (self.settings.GOOGLE_CLIENT_SECRET or "").strip()
        redirect_uri = (
            self.settings.GOOGLE_REDIRECT_URI
            or f"{self.settings.FRONTEND_APP_URL.rstrip('/')}/app/integrations/google-drive/callback"
        )
        if not client_id or not client_secret:
            raise GoogleDriveAPIError(
                "Google OAuth credentials (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET) are not configured.",
                status_code=503,
            )
        return client_id, client_secret, redirect_uri

    def build_authorize_url(self, state: str) -> str:
        client_id, _, redirect_uri = self._require_oauth_config()
        params = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": self.SCOPES,
                "access_type": "offline",
                "prompt": "consent",
                "state": state,
            }
        )
        return f"https://accounts.google.com/o/oauth2/v2/auth?{params}"

    def exchange_code(self, code: str) -> dict[str, Any]:
        client_id, client_secret, redirect_uri = self._require_oauth_config()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "redirect_uri": redirect_uri,
                        "grant_type": "authorization_code",
                    },
                )
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Network error contacting Google OAuth: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError(
                f"Google OAuth token exchange failed: {resp.text}", status_code=400
            )
        return resp.json()

    def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        client_id, client_secret, _ = self._require_oauth_config()
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Failed refreshing Google Drive token: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError(
                f"Google Drive token refresh failed: {resp.text}", status_code=401
            )
        return resp.json()

    def get_user_email(self, access_token: str) -> str:
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(
                    f"{self.api_base}/oauth2/v2/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Failed fetching Google user profile: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError("Failed fetching Google account email.", status_code=400)
        return str(resp.json().get("email") or "google-drive-user")

    def list_folders(self, access_token: str) -> list[dict[str, Any]]:
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.get(
                    f"{self.api_base}/drive/v3/files",
                    headers={"Authorization": f"Bearer {access_token}"},
                    params={
                        "q": "mimeType = 'application/vnd.google-apps.folder' and trashed = false",
                        "fields": "files(id,name,modifiedTime,webViewLink)",
                        "pageSize": 100,
                    },
                )
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Failed listing Google Drive folders: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError(
                f"Google Drive folder discovery failed: {resp.text[:300]}",
                status_code=502 if resp.status_code >= 500 else resp.status_code,
            )
        return list((resp.json() or {}).get("files") or [])

    def list_folder_files(
        self, access_token: str, folder_id: str
    ) -> list[dict[str, Any]]:
        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.get(
                    f"{self.api_base}/drive/v3/files",
                    headers={"Authorization": f"Bearer {access_token}"},
                    params={
                        "q": f"'{folder_id}' in parents and trashed = false and mimeType != 'application/vnd.google-apps.folder'",
                        "fields": "files(id,name,mimeType,size,modifiedTime,webViewLink)",
                        "pageSize": 100,
                    },
                )
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Failed listing Drive folder files: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError(
                f"Google Drive file discovery failed: {resp.text[:300]}",
                status_code=502 if resp.status_code >= 500 else resp.status_code,
            )
        return list((resp.json() or {}).get("files") or [])

    def download_file_bytes(
        self, access_token: str, file_id: str, mime_type: str | None, filename: str
    ) -> tuple[bytes, str, str]:
        export_spec = self.EXPORT_MIME_MAP.get(mime_type or "")
        try:
            with httpx.Client(timeout=30.0) as client:
                if export_spec is not None:
                    export_mime, ext = export_spec
                    resp = client.get(
                        f"{self.api_base}/drive/v3/files/{file_id}/export",
                        headers={"Authorization": f"Bearer {access_token}"},
                        params={"mimeType": export_mime},
                    )
                    out_name = filename if filename.lower().endswith(ext) else f"{filename}{ext}"
                    out_mime = export_mime
                else:
                    resp = client.get(
                        f"{self.api_base}/drive/v3/files/{file_id}",
                        headers={"Authorization": f"Bearer {access_token}"},
                        params={"alt": "media"},
                    )
                    out_name = filename
                    out_mime = mime_type or "application/octet-stream"
        except httpx.RequestError as exc:
            raise GoogleDriveAPIError(f"Failed downloading Drive file: {exc}") from exc
        if resp.status_code >= 400:
            raise GoogleDriveAPIError(
                f"Google Drive file download failed ({resp.status_code}).", status_code=502
            )
        return resp.content, out_name, out_mime
