from functools import lru_cache
from pathlib import Path
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


REQSORA_APP = "REQSORA"
REQSORA_VERSION = "1.0.0"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = REQSORA_APP
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/reqsora_db"
    TEST_DATABASE_URL: str | None = None

    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Dedicated key for encrypting OAuth tokens & webhook secrets at rest (falls back to JWT_SECRET_KEY)
    INTEGRATION_ENCRYPTION_KEY: str | None = None

    FRONTEND_APP_URL: str = "http://localhost:5173"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"

    # --- GitHub App Integration (Phase 2.1) ---
    GITHUB_APP_ID: str | None = None
    GITHUB_APP_SLUG: str | None = None
    GITHUB_APP_PRIVATE_KEY: str | None = None
    GITHUB_APP_PRIVATE_KEY_PATH: str | None = None
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    GITHUB_WEBHOOK_SECRET: str | None = None
    GITHUB_API_BASE_URL: str = "https://api.github.com"
    GITHUB_INSTALL_STATE_EXPIRE_MINUTES: int = 15

    # --- Jira Cloud Integration (OAuth 2.0 3LO) ---
    JIRA_CLIENT_ID: str | None = None
    JIRA_CLIENT_SECRET: str | None = None
    JIRA_REDIRECT_URI: str | None = None
    JIRA_WEBHOOK_SECRET: str | None = None
    JIRA_AUTH_BASE_URL: str = "https://auth.atlassian.com"
    JIRA_API_BASE_URL: str = "https://api.atlassian.com"

    # --- Slack Integration (OAuth v2 & Events API) ---
    SLACK_CLIENT_ID: str | None = None
    SLACK_CLIENT_SECRET: str | None = None
    SLACK_REDIRECT_URI: str | None = None
    SLACK_SIGNING_SECRET: str | None = None
    SLACK_API_BASE_URL: str = "https://slack.com/api"

    # --- Google Drive Integration (OAuth 2.0) ---
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    GOOGLE_REDIRECT_URI: str | None = None
    GOOGLE_DRIVE_WEBHOOK_TOKEN: str | None = None
    GOOGLE_API_BASE_URL: str = "https://www.googleapis.com"

    # --- Document Ingestion & Vector Retrieval ---
    MAX_DOCUMENT_UPLOAD_MB: int = 20
    DOCUMENT_CHUNK_SIZE_CHARS: int = 1200
    DOCUMENT_CHUNK_OVERLAP_CHARS: int = 180
    VECTOR_SEARCH_BACKEND: str = "auto"  # auto | pgvector | cosine_python

    # --- AI Intelligence Providers ---
    AI_PROVIDER: str = "gemini"  # gemini | openai | openai_compatible | deterministic
    AI_TIMEOUT_SECONDS: int = 45
    AI_MAX_RETRIES: int = 2
    AI_MAX_OUTPUT_TOKENS: int = 4096

    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    GEMINI_API_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"

    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_API_BASE_URL: str = "https://api.openai.com/v1"

    OPENAI_COMPATIBLE_API_KEY: str | None = None
    OPENAI_COMPATIBLE_MODEL: str | None = None
    OPENAI_COMPATIBLE_BASE_URL: str | None = None

    EMBEDDING_PROVIDER: str = "auto"  # auto | gemini | openai | local_hash

    # --- Automation / n8n Outbound & Inbound Infrastructure ---
    # Keep inbound (n8n -> REQSORA) and outbound (REQSORA -> n8n) credentials strictly separate.
    N8N_DEFAULT_BASE_URL: str | None = None
    N8N_CALLBACK_SECRET: str | None = None  # Inbound callback webhook secret
    ALLOW_LEGACY_CALLBACK_HEADER: bool = False  # Gates deprecated X-DeliveryGuard-Secret
    N8N_INBOUND_SERVICE_KEY: str | None = None  # Inbound service-to-service API key
    N8N_OUTBOUND_API_KEY: str | None = None  # Outbound API key sent to n8n triggers
    N8N_OUTBOUND_SIGNING_SECRET: str | None = None  # Outbound HMAC signing secret fallback
    N8N_OUTBOUND_TIMEOUT_SECONDS: int = 15
    N8N_MAX_RETRIES: int = 3
    N8N_EVENT_LEASE_SECONDS: int = 300
    N8N_RETRY_BASE_BACKOFF_SECONDS: int = 60
    N8N_RETRY_MAX_BACKOFF_SECONDS: int = 3600
    REPORT_STORAGE_DIR: str | None = None

    # --- Email Notification Provider Abstraction ---
    EMAIL_PROVIDER: str = "disabled"  # disabled | smtp | console
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True

    CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | List[str]) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    def get_github_private_key(self) -> str | None:
        """Return normalized PEM private key from env string or key file path."""
        if self.GITHUB_APP_PRIVATE_KEY and self.GITHUB_APP_PRIVATE_KEY.strip():
            raw = self.GITHUB_APP_PRIVATE_KEY.strip()
            if "\\n" in raw and "\n" not in raw:
                raw = raw.replace("\\n", "\n")
            return raw

        if self.GITHUB_APP_PRIVATE_KEY_PATH and self.GITHUB_APP_PRIVATE_KEY_PATH.strip():
            key_path = Path(self.GITHUB_APP_PRIVATE_KEY_PATH.strip())
            if key_path.is_file():
                return key_path.read_text(encoding="utf-8").strip()

        return None

    @property
    def is_github_app_configured(self) -> bool:
        return bool(
            self.GITHUB_APP_ID
            and self.GITHUB_APP_ID.strip()
            and self.GITHUB_APP_SLUG
            and self.GITHUB_APP_SLUG.strip()
            and self.get_github_private_key()
        )

    @property
    def is_github_webhook_configured(self) -> bool:
        return bool(self.GITHUB_WEBHOOK_SECRET and self.GITHUB_WEBHOOK_SECRET.strip())

    @property
    def is_jira_configured(self) -> bool:
        return bool(
            self.JIRA_CLIENT_ID
            and self.JIRA_CLIENT_ID.strip()
            and self.JIRA_CLIENT_SECRET
            and self.JIRA_CLIENT_SECRET.strip()
        )

    @property
    def is_slack_configured(self) -> bool:
        return bool(
            self.SLACK_CLIENT_ID
            and self.SLACK_CLIENT_ID.strip()
            and self.SLACK_CLIENT_SECRET
            and self.SLACK_CLIENT_SECRET.strip()
        )

    @property
    def is_google_drive_configured(self) -> bool:
        return bool(
            self.GOOGLE_CLIENT_ID
            and self.GOOGLE_CLIENT_ID.strip()
            and self.GOOGLE_CLIENT_SECRET
            and self.GOOGLE_CLIENT_SECRET.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
