import base64
import hashlib
from cryptography.fernet import Fernet
from app.core.config import get_settings


def _fernet() -> Fernet:
    # derive a stable 32-byte urlsafe-base64 key from AUTH_SECRET
    digest = hashlib.sha256(get_settings().AUTH_SECRET.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().decrypt(value.encode()).decode()
