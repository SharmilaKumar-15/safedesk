"""Staff keys and saved API credentials."""

import base64
import hashlib
from urllib.parse import urlsplit

from cryptography.fernet import Fernet

from app.config import settings


def hash_key(key: str) -> str:
    """Staff keys are long and random, so a plain SHA-256 is enough. Only the hash is stored."""
    return hashlib.sha256(key.encode()).hexdigest()


def _cipher() -> Fernet:
    digest = hashlib.sha256(settings.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(text: str) -> str:
    return _cipher().encrypt(text.encode()).decode()


def decrypt(text: str) -> str:
    return _cipher().decrypt(text.encode()).decode()


def is_allowed_url(url: str) -> bool:
    """Actions may only call hosts on the allow list."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme in ("http", "https") and "{" not in parts.netloc and host in settings.allowed_hosts
