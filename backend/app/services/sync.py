from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.db.models import Integration, Meeting, User, utcnow
from app.services import graph
from app.services.ingest import ingest_transcript


def _valid_token(db: Session, integ: Integration) -> str | None:
    """Return a usable access token, refreshing if expired."""
    s = get_settings()
    if integ.expires_at and integ.expires_at > utcnow():
        return decrypt(integ.access_token_enc)
    refresh = decrypt(integ.refresh_token_enc)
    if not refresh:
        return decrypt(integ.access_token_enc)
    endpoint = s.AUTH_MICROSOFT_ENTRA_ID_ISSUER.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/token"
    try:
        tok = graph.refresh_token(endpoint, s.AUTH_MICROSOFT_ENTRA_ID_ID,
                                  s.AUTH_MICROSOFT_ENTRA_ID_SECRET, refresh)
    except Exception:
        integ.status = "error"
        db.commit()  # persist the error flag so it's visible operationally
        return None
    from datetime import timedelta
    integ.access_token_enc = encrypt(tok["access_token"])
    if tok.get("refresh_token"):
        integ.refresh_token_enc = encrypt(tok["refresh_token"])
    integ.expires_at = utcnow() + timedelta(seconds=int(tok.get("expires_in", 3600)))
    return tok["access_token"]


def sync_user(db: Session, user: User, days: int = 3) -> dict:
    """Fetch the user's recent transcribed meetings and ingest any not seen before."""
    integ = db.execute(select(Integration).where(
        Integration.user_id == user.id, Integration.provider == "microsoft")
    ).scalar_one_or_none()
    if not integ:
        return {"ingested": 0, "error": "not connected"}
    token = _valid_token(db, integ)
    if not token:
        return {"ingested": 0, "error": "token refresh failed"}
    items = graph.list_recent_transcripts(token, days=days)
    ingested = 0
    for it in items:
        # dedupe per TRANSCRIPT, not per meeting — a recurring series shares one
        # onlineMeeting id, so keying on meetingId alone would ingest only the
        # first occurrence and skip every later standup
        event_key = f"{it['meetingId']}:{it['transcriptId']}"
        seen = db.execute(select(Meeting.id).where(
            Meeting.owner_id == user.id, Meeting.graph_event_id == event_key)
        ).first()
        if seen:
            continue
        raw = graph.fetch_transcript_text(token, it["meetingId"], it["transcriptId"])
        if not raw.strip():
            continue
        # Graph calendarView returns a NAIVE UTC string — treat missing tzinfo as
        # UTC before normalizing (don't let the host's local offset shift it)
        dt = datetime.fromisoformat(it["start"].replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        starts = dt.astimezone(timezone.utc).replace(tzinfo=None)
        try:
            ingest_transcript(db, owner=user, raw_text=raw, subject=it["subject"],
                              meeting_date=starts.date(), source="graph",
                              graph_event_id=event_key, starts_at=starts)
            db.commit()
            ingested += 1
        except IntegrityError:
            # a concurrent sync (manual + scheduled) already ingested this meeting
            db.rollback()
    return {"ingested": ingested}
