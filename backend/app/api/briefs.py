"""Brief routes (B3).

GET  /api/brief?kind=morning|evening  -> the caller's cached brief, or null.
POST /api/brief/refresh?kind=         -> regenerate the caller's brief now.

A brief is strictly the caller's own — there is no path to read anyone else's.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.db.models import Brief, User
from app.services.brief_svc import generate_brief
from app.services.dates import today_key
from app.services.insights import brief_out

router = APIRouter(prefix="/api", tags=["briefs"])


@router.get("/brief")
def get_brief(kind: str = Query(default="morning"), db: Session = Depends(get_db),
              me: User = Depends(get_current_user)):
    b = db.execute(
        select(Brief)
        .where(Brief.recipient_id == me.id)
        .where(Brief.brief_date == today_key())
        .where(Brief.kind == kind)
    ).scalar_one_or_none()
    return brief_out(b) if b else None


@router.post("/brief/refresh")
def refresh_brief(kind: str = Query(default="morning"), db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    b = generate_brief(db, me, today_key(), kind)
    return brief_out(b)
