import re
from pathlib import Path
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_PATTERNS = (
    "secret",
    "token",
    "password",
    "passwd",
    "authorization",
    "api_key",
    "apikey",
    "private_key",
    "credential",
    "cookie",
    "set-cookie",
    "encryption_key",
    "client_secret",
    "signing_secret",
    "service_key",
    "webhook_secret",
    "signature",
)

_PRIVATE_CONTENT_KEYS = (
    "raw_text",
    "normalized_text",
    "extracted_text",
    "raw_bytes",
    "file_bytes",
    "file_content",
    "document_content",
)

_URL_CRED_RE = re.compile(r"(https?://)([^:/@\s]+):([^@\s]+)@")
_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-~+/]+=*")
_SK_KEY_RE = re.compile(r"\b(sk-[A-Za-z0-9_\-]{12,}|ghp_[A-Za-z0-9]{16,}|xox[baprs]-[A-Za-z0-9\-]{10,})\b")
_QUERY_SECRET_RE = re.compile(
    r"(?i)([?&](?:token|key|secret|api_key|sig|signature|password|access_token|refresh_token|client_secret)=)[^&\s]+"
)
_KV_SECRET_RE = re.compile(
    r"(?i)\b((?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|signing[_-]?secret|service[_-]?key|webhook[_-]?secret|password|secret|token)\s*[:=]\s*)['\"]?[^\s&,;'\"}\]]+"
)
_CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+")


def _is_sensitive_key(key: str, *, redact_private_content: bool = True) -> bool:
    lower = key.lower().strip()
    if any(p in lower for p in _SENSITIVE_KEY_PATTERNS):
        return True
    if redact_private_content and lower in _PRIVATE_CONTENT_KEYS:
        return True
    return False


def sanitize_error_message(message: str | None, max_length: int = 1000) -> str | None:
    """Scrub secrets, URL credentials, bearer tokens, and control chars from error strings."""
    if message is None:
        return None
    cleaned = _CTRL_CHAR_RE.sub(" ", str(message))
    cleaned = _URL_CRED_RE.sub(rf"\1{REDACTED}:{REDACTED}@", cleaned)
    cleaned = _BEARER_RE.sub(rf"\1{REDACTED}", cleaned)
    cleaned = _SK_KEY_RE.sub(REDACTED, cleaned)
    cleaned = _QUERY_SECRET_RE.sub(rf"\1{REDACTED}", cleaned)
    cleaned = _KV_SECRET_RE.sub(rf"\1{REDACTED}", cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3] + "..."
    return cleaned


def sanitize_log_value(value: str | None, max_length: int = 240) -> str:
    """Sanitize a scalar value before writing it to logs."""
    if value is None:
        return ""
    return sanitize_error_message(value, max_length=max_length) or ""


def redact_sensitive_data(
    data: Any,
    *,
    max_depth: int = 6,
    max_string_length: int = 2000,
    redact_private_content: bool = True,
) -> Any:
    """Recursively redact sensitive keys and secret-like string values in JSON payloads."""
    if max_depth <= 0:
        return "[TRUNCATED]"
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            key_str = str(k)
            if _is_sensitive_key(key_str, redact_private_content=redact_private_content):
                sanitized[key_str] = REDACTED
            else:
                sanitized[key_str] = redact_sensitive_data(
                    v,
                    max_depth=max_depth - 1,
                    max_string_length=max_string_length,
                    redact_private_content=redact_private_content,
                )
        return sanitized
    if isinstance(data, list):
        return [
            redact_sensitive_data(
                item,
                max_depth=max_depth - 1,
                max_string_length=max_string_length,
                redact_private_content=redact_private_content,
            )
            for item in data[:200]
        ]
    if isinstance(data, str):
        return sanitize_error_message(data, max_length=max_string_length) or ""
    return data


def is_safe_storage_path(base_dir: Path, candidate: Path) -> bool:
    """Ensure candidate resolves strictly inside base_dir (prevents path traversal)."""
    try:
        resolved_base = base_dir.resolve()
        resolved_target = candidate.resolve()
        return resolved_target.is_relative_to(resolved_base)
    except (OSError, ValueError):
        return False
