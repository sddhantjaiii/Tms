"""Agent keys + agent-filed standups.

An agent key lets an automation file standups AS a human user. Only the
sha256 hash of a key is ever stored (see app.services.agent_auth); the raw key
is returned exactly ONCE, at creation time. The agent standup endpoint
authenticates via the `X-Agent-Key` header instead of a session cookie.
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.db.models import AgentKey, Standup, User, utcnow
from app.services.agent_auth import generate_key, verify_agent_key
from app.services.audit import log_audit

router = APIRouter(prefix="/api", tags=["agent-keys"])


class AgentKeyIn(BaseModel):
    label: str | None = None


class AgentStandupIn(BaseModel):
    date: date
    kind: str
    yesterday: str | None = None
    today: str | None = None
    blockers: str | None = None


def _key_out(k: AgentKey) -> dict:
    """Serialize an agent key WITHOUT ever exposing its hash or raw value."""
    return {
        "id": str(k.id),
        "label": k.label,
        "active": k.active,
        "createdAt": k.created_at.isoformat() if k.created_at else None,
        "lastUsedAt": k.last_used_at.isoformat() if k.last_used_at else None,
    }


@router.post("/agent-keys")
def create_agent_key(body: AgentKeyIn, db: Session = Depends(get_db),
                     me: User = Depends(get_current_user)):
    raw, key_hash = generate_key()
    label = body.label.strip() if body.label and body.label.strip() else None
    k = AgentKey(user_id=me.id, key_hash=key_hash, label=label)
    db.add(k)
    db.commit()
    log_audit(db, actor=me, action="agent_key.create", entity="agent_key",
              entity_id=str(k.id))
    # raw is shown ONCE; it is never persisted or returned again.
    return {"id": str(k.id), "key": raw}


@router.get("/agent-keys")
def list_agent_keys(db: Session = Depends(get_db),
                    me: User = Depends(get_current_user)):
    rows = db.execute(
        select(AgentKey).where(AgentKey.user_id == me.id)
        .order_by(AgentKey.created_at.desc())
    ).scalars().all()
    return [_key_out(k) for k in rows]


@router.delete("/agent-keys/{key_id}")
def delete_agent_key(key_id: uuid.UUID, db: Session = Depends(get_db),
                     me: User = Depends(get_current_user)):
    k = db.get(AgentKey, key_id)
    if not k or k.user_id != me.id:
        raise HTTPException(404, "Not found")
    db.delete(k)
    db.commit()
    log_audit(db, actor=me, action="agent_key.delete", entity="agent_key",
              entity_id=str(key_id))
    return {"ok": True}


@router.post("/agent/standup")
def agent_standup(body: AgentStandupIn, db: Session = Depends(get_db),
                  x_agent_key: str | None = Header(default=None, alias="X-Agent-Key")):
    user = verify_agent_key(db, x_agent_key or "")
    if user is None:
        raise HTTPException(401, "Invalid agent key")
    kind = "evening" if body.kind == "evening" else "morning"

    def clean(v): return v.strip() if v and v.strip() else None
    stmt = pg_insert(Standup).values(
        user_id=user.id, date=body.date, kind=kind,
        yesterday=clean(body.yesterday), today=clean(body.today),
        blockers=clean(body.blockers), source="agent",
    ).on_conflict_do_update(
        index_elements=["user_id", "date", "kind"],
        set_={"yesterday": clean(body.yesterday), "today": clean(body.today),
              "blockers": clean(body.blockers), "source": "agent",
              "updated_at": utcnow()},
    )
    db.execute(stmt)
    db.commit()
    log_audit(db, actor=user, action="standup.upsert", entity="standup",
              entity_id=f"{user.id}/{body.date}/{kind}", via_ai=True)
    return {"ok": True}
