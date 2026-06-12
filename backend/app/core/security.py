from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from app.core.config import get_settings

COOKIE_NAME = "pulse_session"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_session_token(user_id: str, ttl: timedelta | None = None) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + (ttl or timedelta(days=s.SESSION_TTL_DAYS))
    return jwt.encode({"sub": user_id, "exp": exp}, s.AUTH_SECRET, algorithm="HS256")


def decode_session_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, get_settings().AUTH_SECRET, algorithms=["HS256"])
        return str(payload["sub"])
    except jwt.PyJWTError:
        return None
