"""Agent API key auth — keys let an automation file standups AS a human user.

Only the sha256 hash of a key is ever stored; the raw key is shown to the
creator exactly once. Foundation implements this fully (small + shared).
"""
import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AgentKey, User, utcnow

_KEY_PREFIX = "pak_"  # pulse agent key


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def generate_key() -> tuple[str, str]:
    """Return (raw_key, sha256_hash). Store only the hash; show the raw once."""
    raw = _KEY_PREFIX + secrets.token_urlsafe(32)
    return raw, _sha256(raw)


def verify_agent_key(db: Session, raw: str) -> User | None:
    """Resolve a raw agent key to its active user, stamping last_used_at.
    Returns None for unknown / inactive keys or inactive users."""
    if not raw:
        return None
    key = db.execute(
        select(AgentKey).where(AgentKey.key_hash == _sha256(raw), AgentKey.active.is_(True))
    ).scalar_one_or_none()
    if key is None:
        return None
    user = db.get(User, key.user_id)
    if user is None or not user.active:
        return None
    key.last_used_at = utcnow()
    db.commit()
    return user
