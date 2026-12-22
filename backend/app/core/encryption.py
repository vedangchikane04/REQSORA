import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


@lru_cache(maxsize=4)
def _build_fernet(secret_seed: str) -> Fernet:
    """Derive a deterministic 32-byte URL-safe Fernet key from configuration."""
    digest = hashlib.sha256(secret_seed.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def _get_fernet() -> Fernet:
    settings = get_settings()
    seed = (settings.INTEGRATION_ENCRYPTION_KEY or "").strip() or settings.JWT_SECRET_KEY
    return _build_fernet(seed)


def encrypt_secret(plaintext: str | None) -> str | None:
    """Encrypt an integration token or webhook secret for database storage."""
    if plaintext is None or plaintext == "":
        return None
    token = _get_fernet().encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_secret(ciphertext: str | None) -> str | None:
    """Decrypt an integration token or webhook secret stored in the database."""
    if ciphertext is None or ciphertext == "":
        return None
    try:
        plain = _get_fernet().decrypt(ciphertext.encode("utf-8"))
        return plain.decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored integration secret with current key.") from exc
