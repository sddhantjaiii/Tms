from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.core.security import (COOKIE_NAME, create_session_token,
                               hash_password, verify_password)
from app.db.models import AiProposal, User
from app.schemas import MeResponse, UserOut
from app.services.audit import log_audit

router = APIRouter(prefix="/api", tags=["auth"])

# bcrypt always runs on login, even for unknown emails, so response timing
# can't reveal whether an account exists
_DUMMY_HASH = hash_password("pulse-timing-pad")


class LoginIn(BaseModel):
    email: str
    password: str


class PasswordIn(BaseModel):
    currentPassword: str
    newPassword: str


def _set_cookie(response: Response, token: str):
    s = get_settings()
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax",
                        secure=s.COOKIE_SECURE, max_age=s.SESSION_TTL_DAYS * 86400, path="/")


def _me_payload(db: Session, me: User) -> MeResponse:
    ids = visible_user_ids(db, me)
    manager = is_manager(db, me)
    pending = 0
    if manager:
        q = select(func.count()).select_from(AiProposal).where(AiProposal.status == "pending")
        if not me.is_admin:
            q = q.where(AiProposal.user_id.in_(ids))
        pending = db.execute(q).scalar_one()
    return MeResponse(user=UserOut.from_user(me), isManager=manager, pendingProposals=pending)


@router.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> MeResponse:
    email = body.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    pwd_ok = verify_password(
        body.password,
        user.password_hash if user and user.password_hash else _DUMMY_HASH,
    )
    if not user or not user.password_hash or not user.active or not pwd_ok:
        raise HTTPException(401, "Wrong email or password")
    _set_cookie(response, create_session_token(str(user.id)))
    return _me_payload(db, user)


@router.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")
    return {"ok": True}


@router.get("/me")
def me(db: Session = Depends(get_db), me: User = Depends(get_current_user)) -> MeResponse:
    return _me_payload(db, me)


@router.post("/me/password")
def change_password(body: PasswordIn, response: Response,
                    db: Session = Depends(get_db),
                    me: User = Depends(get_current_user)):
    if len(body.newPassword) < 8:
        raise HTTPException(400, "New password must be at least 8 characters")
    if not me.password_hash or not verify_password(body.currentPassword, me.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    me.password_hash = hash_password(body.newPassword)
    db.commit()
    # rotate the session so a cookie stolen before the change can't ride out its TTL
    _set_cookie(response, create_session_token(str(me.id)))
    log_audit(db, actor=me, action="user.password_change", entity="user", entity_id=str(me.id))
    return {"ok": True}
