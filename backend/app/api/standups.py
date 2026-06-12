import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, visible_user_ids
from app.db.models import Standup, User, utcnow
from app.services.audit import log_audit

router = APIRouter(prefix="/api", tags=["standups"])


class StandupIn(BaseModel):
    userId: uuid.UUID | None = None
    date: date
    kind: str
    yesterday: str | None = None
    today: str | None = None
    blockers: str | None = None
    mood: int | None = None


@router.get("/standups")
def list_standups(
    date_from: date = Query(alias="from"),
    date_to: date = Query(alias="to"),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    ids = visible_user_ids(db, me)
    rows = db.execute(
        select(Standup).options(joinedload(Standup.user))
        .where(Standup.user_id.in_(ids), Standup.date >= date_from, Standup.date <= date_to)
        .order_by(Standup.date.desc())
    ).scalars().all()
    return [{
        "id": str(s.id), "userId": str(s.user_id), "userName": s.user.name,
        "date": s.date.isoformat(), "kind": s.kind, "yesterday": s.yesterday,
        "today": s.today, "blockers": s.blockers, "source": s.source,
    } for s in rows]


@router.put("/standups")
def upsert_standup(body: StandupIn, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    target = body.userId or me.id
    if target != me.id and not can_manage(db, me, target):
        raise HTTPException(403, "Not allowed to edit this member's standup")
    kind = "evening" if body.kind == "evening" else "morning"

    def clean(v): return v.strip() if v and v.strip() else None
    mood = max(1, min(5, body.mood)) if body.mood is not None else None
    stmt = pg_insert(Standup).values(
        user_id=target, date=body.date, kind=kind,
        yesterday=clean(body.yesterday), today=clean(body.today),
        blockers=clean(body.blockers), mood=mood, source="manual",
    ).on_conflict_do_update(
        index_elements=["user_id", "date", "kind"],
        set_={"yesterday": clean(body.yesterday), "today": clean(body.today),
              "blockers": clean(body.blockers), "mood": mood,
              "updated_at": utcnow()},
    )
    db.execute(stmt)
    db.commit()
    log_audit(db, actor=me, action="standup.upsert", entity="standup",
              entity_id=f"{target}/{body.date}/{kind}")
    return {"ok": True}
