"""Rollup routes (B2).

GET own rollups, generate a draft, approve (owner only, optional edit).
"""
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager
from app.db.models import Rollup, User
from app.services.dates import today_key
from app.services.insights import rollup_out
from app.services.rollup_svc import approve_rollup, generate_rollup

router = APIRouter(prefix="/api", tags=["rollups"])


class ApproveIn(BaseModel):
    summaryMd: str | None = None


@router.get("/rollups")
def list_rollups(date: date | None = Query(default=None), db: Session = Depends(get_db),
                 me: User = Depends(get_current_user)):
    q = select(Rollup).where(Rollup.manager_id == me.id)
    if date is not None:
        q = q.where(Rollup.roll_date == date)
    q = q.order_by(Rollup.roll_date.desc(), Rollup.created_at.desc())
    return [rollup_out(r) for r in db.execute(q).scalars().all()]


@router.post("/rollups/generate")
def generate(date: date | None = Query(default=None), kind: str = Query(default="evening"),
             db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Only managers can generate rollups")
    day = date or today_key()
    roll = generate_rollup(db, me, day, kind=kind)
    return rollup_out(roll)


@router.post("/rollups/{rollup_id}/approve")
def approve(rollup_id: uuid.UUID, body: ApproveIn | None = None,
            db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    roll = db.get(Rollup, rollup_id)
    if not roll:
        raise HTTPException(404, "Not found")
    if roll.manager_id != me.id:
        raise HTTPException(403, "Only the owner can approve this rollup")
    approve_rollup(db, roll, summary_md=(body.summaryMd if body else None))
    return {"ok": True}
