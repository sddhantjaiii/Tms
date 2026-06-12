import hmac
import secrets
from fastapi import APIRouter, Cookie, Depends, HTTPException, Query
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

# httpOnly cookie holding the per-request OAuth nonce — binds the callback to the
# same authenticated browser that started /connect (prevents account-linking CSRF)
STATE_COOKIE = "ms_oauth_state"


def _token_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/token"


def _authorize_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/authorize"


def _redirect_uri() -> str:
    return get_settings().PUBLIC_BASE_URL.rstrip("/") + "/api/integrations/microsoft/callback"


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
    nonce = secrets.token_urlsafe(32)
    params = urlencode({"client_id": s.AUTH_MICROSOFT_ENTRA_ID_ID, "response_type": "code",
                        "redirect_uri": _redirect_uri(), "response_mode": "query",
                        "scope": SCOPES, "state": nonce})
    resp = RedirectResponse(f"{_authorize_endpoint()}?{params}")
    resp.set_cookie(STATE_COOKIE, nonce, httponly=True, samesite="lax",
                    secure=s.COOKIE_SECURE, max_age=600, path="/")
    return resp


@router.get("/microsoft/callback")
def callback(code: str = Query(...), state: str = Query(...),
             db: Session = Depends(get_db), me: User = Depends(get_current_user),
             ms_oauth_state: str | None = Cookie(default=None, alias=STATE_COOKIE)):
    # require the same authenticated session that started the flow AND a matching
    # per-request nonce — tokens are always written to the logged-in user (me.id),
    # so a forged/replayed callback can't link a Microsoft account to someone else
    s = get_settings()
    if not s.microsoft_enabled:
        raise HTTPException(400, "Microsoft 365 connect is not configured.")
    if not ms_oauth_state or not hmac.compare_digest(ms_oauth_state, state):
        raise HTTPException(400, "Invalid OAuth state")
    try:
        tok = exchange_code(_token_endpoint(), s.AUTH_MICROSOFT_ENTRA_ID_ID,
                            s.AUTH_MICROSOFT_ENTRA_ID_SECRET, code, _redirect_uri())
    except Exception:
        raise HTTPException(400, "Microsoft rejected the sign-in. Please try connecting again.")
    from datetime import timedelta
    expires = utcnow() + timedelta(seconds=int(tok.get("expires_in", 3600)))
    stmt = pg_insert(Integration).values(
        user_id=me.id, provider="microsoft",
        access_token_enc=encrypt(tok["access_token"]),
        refresh_token_enc=encrypt(tok.get("refresh_token")),
        scopes=SCOPES, status="connected", expires_at=expires, updated_at=utcnow(),
    ).on_conflict_do_update(
        constraint="integration_user_provider_idx",
        set_={"access_token_enc": encrypt(tok["access_token"]),
              "refresh_token_enc": encrypt(tok.get("refresh_token")),
              "status": "connected", "expires_at": expires, "updated_at": utcnow()})
    db.execute(stmt); db.commit()
    log_audit(db, actor=me, action="integration.connect", entity="integration",
              entity_id="microsoft")
    resp = RedirectResponse(s.PUBLIC_BASE_URL.rstrip("/") + "/integrations?connected=1")
    resp.delete_cookie(STATE_COOKIE, path="/")  # single-use nonce
    return resp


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
