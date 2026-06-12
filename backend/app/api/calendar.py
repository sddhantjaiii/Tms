"""Calendar routes (B4).

GET /api/calendar?month=YYYY-MM-01 returns the caller's subtree meetings for
that month, grouped by day. Manager-gated. Only non-empty days are returned,
sorted ascending. Meeting dicts reuse the shape from app/api/meetings.py
list_meetings.
"""
from datetime import date as date_t, datetime, time
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.db.models import Meeting, User
from app.services.dates import today_key

router = APIRouter(prefix="/api", tags=["calendar"])


def _month_bounds(month: date_t) -> tuple[date_t, date_t]:
    """First day of `month` and the first day of the following month."""
    first = month.replace(day=1)
    nxt = first.replace(year=first.year + 1, month=1) if first.month == 12 \
        else first.replace(month=first.month + 1)
    return first, nxt


def _meeting_out(m: Meeting) -> dict:
    return {
        "id": str(m.id), "subject": m.subject, "ownerName": m.owner.name,
        "startsAt": m.starts_at.isoformat() if m.starts_at else None,
        "classification": m.classification, "hasTranscript": m.has_transcript,
        "transcriptId": str(m.transcript_id) if m.transcript_id else None,
        "source": m.source, "status": m.status,
    }


@router.get("/calendar")
def get_calendar(month: date_t | None = Query(default=None), db: Session = Depends(get_db),
                 me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    first, nxt = _month_bounds(month or today_key())
    lo = datetime.combine(first, time.min)
    hi = datetime.combine(nxt, time.min)
    ids = visible_user_ids(db, me)
    # group by starts_at date, falling back to created_at when starts_at is null;
    # keep a meeting if that effective grouping moment lands inside the month.
    effective = func.coalesce(Meeting.starts_at, Meeting.created_at)
    q = (select(Meeting).options(joinedload(Meeting.owner))
         .where(Meeting.owner_id.in_(ids))
         .where(effective >= lo, effective < hi)
         .order_by(effective))
    rows = db.execute(q).scalars().all()
    groups: dict[date_t, list[dict]] = {}
    for m in rows:
        d = (m.starts_at or m.created_at).date()
        groups.setdefault(d, []).append(_meeting_out(m))
    return [{"date": d.isoformat(), "meetings": groups[d]} for d in sorted(groups)]
