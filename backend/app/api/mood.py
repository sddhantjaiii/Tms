"""Team mood trend router (B3).

GET /api/mood?from=&to= — manager-gated daily-average mood across the caller's
subtree standups that carry a mood. Returns ONLY the per-day average + count,
never an individual member's mood to a non-self (no per-person leak).
"""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.db.models import Standup, User

router = APIRouter(prefix="/api", tags=["mood"])


@router.get("/mood")
def mood_trend(
    date_from: date = Query(alias="from"),
    date_to: date = Query(alias="to"),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    # manager-gated: a daily average over the subtree is the privacy guarantee —
    # a non-manager would only see their own mood, so they are refused here.
    if not is_manager(db, me):
        raise HTTPException(403, "Only managers can view team mood trends")
    ids = visible_user_ids(db, me)
    rows = db.execute(
        select(
            Standup.date,
            func.avg(Standup.mood).label("avg_mood"),
            func.count(Standup.id).label("count"),
        )
        .where(
            Standup.user_id.in_(ids),
            Standup.date >= date_from, Standup.date <= date_to,
            Standup.mood.is_not(None),
        )
        .group_by(Standup.date)
        .order_by(Standup.date.asc())
    ).all()
    return [{
        "date": r.date.isoformat(),
        "avgMood": round(float(r.avg_mood), 2),
        "count": r.count,
    } for r in rows]
