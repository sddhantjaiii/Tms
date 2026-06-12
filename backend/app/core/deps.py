import uuid
from typing import Generator
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.security import COOKIE_NAME, decode_session_token
from app.db.base import SessionLocal
from app.db.models import User


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    db: Session = Depends(get_db),
    pulse_session: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> User:
    if not pulse_session:
        raise HTTPException(401, "Not signed in")
    user_id = decode_session_token(pulse_session)
    if not user_id:
        raise HTTPException(401, "Session expired")
    try:
        uid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(401, "Session invalid")
    user = db.get(User, uid)
    if not user or not user.active:
        raise HTTPException(401, "Account unavailable")
    return user


def require_admin(me: User = Depends(get_current_user)) -> User:
    if not me.is_admin:
        raise HTTPException(403, "Admin access required")
    return me
