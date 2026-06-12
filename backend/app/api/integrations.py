import hashlib
import hmac
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.crypto import encrypt
from app.core.deps import get_current_user, get_db
from app.db.models import Integration, User, utcnow
from app.services.audit import log_audit
from app.services.graph import exchange_code

router = APIRouter(prefix="/api/integrations", tags=["integrations"])

SCOPES = ("openid profile email offline_access User.Read Calendars.Read "
          "OnlineMeetings.Read OnlineMeetingTranscript.Read.All")


def _token_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/token"


def _authorize_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/authorize"


def _redirect_uri() -> str:
    return get_settings().PUBLIC_BASE_URL.rstrip("/") + "/api/integrations/microsoft/callback"


def _state_for(user_id: str) -> str:
    sig = hmac.new(get_settings().AUTH_SECRET.encode(), user_id.encode(),
                   hashlib.sha256).hexdigest()[:16]
    return f"{user_id}.{sig}"


def _verify_state(state: str) -> str | None:
    try:
        uid, sig = state.rsplit(".", 1)
    except ValueError:
        return None
    return uid if hmac.compare_digest(_state_for(uid).split(".")[1], sig) else None


@router.get("")
def list_integrations(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    rows = db.execute(select(Integration).where(Integration.user_id == me.id)).scalars().all()
    return [{"provider": r.provider, "status": r.status,
             "expiresAt": r.expires_at.isoformat() if r.expires_at else None,
             "connectedAt": r.created_at.isoformat()} for r in rows]


@router.get("/microsoft/connect")
def connect(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    s = get_settings()
    if not s.microsoft_enabled:
        raise HTTPException(400, "Microsoft 365 connect is not configured. Ask your admin "
                                 "to set the AUTH_MICROSOFT_ENTRA_ID_* environment variables.")
    from urllib.parse import urlencode
    params = urlencode({"client_id": s.AUTH_MICROSOFT_ENTRA_ID_ID, "response_type": "code",
                        "redirect_uri": _redirect_uri(), "response_mode": "query",
                        "scope": SCOPES, "state": _state_for(str(me.id))})
    return RedirectResponse(f"{_authorize_endpoint()}?{params}")


@router.get("/microsoft/callback")
def callback(code: str = Query(...), state: str = Query(...),
             db: Session = Depends(get_db)):
    s = get_settings()
    uid = _verify_state(state)
    if not uid:
        raise HTTPException(400, "Invalid OAuth state")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(400, "Unknown user")
    tok = exchange_code(_token_endpoint(), s.AUTH_MICROSOFT_ENTRA_ID_ID,
                        s.AUTH_MICROSOFT_ENTRA_ID_SECRET, code, _redirect_uri())
    from datetime import timedelta
    expires = utcnow() + timedelta(seconds=int(tok.get("expires_in", 3600)))
    stmt = pg_insert(Integration).values(
        user_id=user.id, provider="microsoft",
        access_token_enc=encrypt(tok["access_token"]),
        refresh_token_enc=encrypt(tok.get("refresh_token")),
        scopes=SCOPES, status="connected", expires_at=expires, updated_at=utcnow(),
    ).on_conflict_do_update(
        constraint="integration_user_provider_idx",
        set_={"access_token_enc": encrypt(tok["access_token"]),
              "refresh_token_enc": encrypt(tok.get("refresh_token")),
              "status": "connected", "expires_at": expires, "updated_at": utcnow()})
    db.execute(stmt); db.commit()
    log_audit(db, actor=user, action="integration.connect", entity="integration",
              entity_id="microsoft")
    return RedirectResponse(s.PUBLIC_BASE_URL.rstrip("/") + "/integrations?connected=1")


@router.delete("/microsoft")
def disconnect(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    db.query(Integration).filter(Integration.user_id == me.id,
                                 Integration.provider == "microsoft").delete()
    db.commit()
    log_audit(db, actor=me, action="integration.disconnect", entity="integration",
              entity_id="microsoft")
    return {"ok": True}


@router.post("/microsoft/sync")
def sync_now(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    from app.core.rbac import is_manager
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    from app.services.sync import sync_user
    return sync_user(db, me)
