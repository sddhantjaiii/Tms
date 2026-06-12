"""Goals / OKRs service.

Foundation owns ONLY the response serializers (`goal_out`, `checkin_out`). The
goal/checkin compute + query bodies are filled by the B1 unit against the
signatures stubbed below (they raise NotImplementedError until then).
"""
import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.rbac import can_manage, can_view
from app.db.models import Goal, GoalCheckin, User, utcnow


def checkin_out(c: GoalCheckin) -> dict:
    return {
        "id": str(c.id),
        "goalId": str(c.goal_id),
        "byUserId": str(c.by_user_id) if c.by_user_id else None,
        "progressPct": c.progress_pct,
        "note": c.note,
        "createdAt": c.created_at.isoformat() if c.created_at else None,
    }


def goal_out(g: Goal, checkins: list[GoalCheckin] | None = None) -> dict:
    rows = list(checkins) if checkins is not None else []
    latest = rows[0].progress_pct if rows else None
    return {
        "id": str(g.id),
        "ownerId": str(g.owner_id),
        "ownerName": g.owner.name if g.owner else None,
        "title": g.title,
        "description": g.description,
        "targetDate": g.target_date.isoformat() if g.target_date else None,
        "status": g.status,
        "latestProgress": latest,
        "checkins": [checkin_out(c) for c in rows],
    }


# --- goal fn bodies (signatures locked by Foundation) ---

_GOAL_STATUSES = {"active", "done", "dropped"}


def _checkins_for(db: Session, goal_id: uuid.UUID) -> list[GoalCheckin]:
    # most-recent first so goal_out's latestProgress (rows[0]) is the latest
    return list(db.execute(
        select(GoalCheckin).where(GoalCheckin.goal_id == goal_id)
        .order_by(GoalCheckin.created_at.desc())
    ).scalars().all())


def _load_goal(db: Session, goal_id: uuid.UUID) -> Goal:
    g = db.execute(
        select(Goal).options(joinedload(Goal.owner)).where(Goal.id == goal_id)
    ).scalar_one_or_none()
    if not g:
        raise HTTPException(404, "Goal not found")
    return g


def list_goals_for(db: Session, me: User, owner_id: uuid.UUID | None) -> list[dict]:
    target = owner_id or me.id
    if target != me.id and not can_view(db, me, target):
        raise HTTPException(403, "Not allowed")
    goals = list(db.execute(
        select(Goal).options(joinedload(Goal.owner))
        .where(Goal.owner_id == target).order_by(Goal.created_at.desc())
    ).scalars().all())
    return [goal_out(g, _checkins_for(db, g.id)) for g in goals]


def create_goal(db: Session, me: User, title: str, description: str | None,
                target_date) -> dict:
    if not title or not title.strip():
        raise HTTPException(400, "Title required")
    g = Goal(owner_id=me.id, title=title.strip(),
             description=(description.strip() if description and description.strip() else None),
             target_date=target_date)
    db.add(g); db.commit(); db.refresh(g)
    return goal_out(g, [])


def update_goal(db: Session, me: User, goal_id: uuid.UUID, data: dict) -> dict:
    g = _load_goal(db, goal_id)
    if g.owner_id != me.id:
        raise HTTPException(403, "Only the owner can edit this goal")
    if "title" in data and (data["title"] or "").strip():
        g.title = data["title"].strip()
    if "description" in data:
        d = data["description"]
        g.description = d.strip() if d and d.strip() else None
    if "targetDate" in data:
        g.target_date = data["targetDate"]
    if "status" in data and data["status"]:
        if data["status"] not in _GOAL_STATUSES:
            raise HTTPException(400, f"Invalid status: {data['status']}")
        g.status = data["status"]
    g.updated_at = utcnow()
    db.commit()
    return {"ok": True}


def checkin_goal(db: Session, me: User, goal_id: uuid.UUID, progress_pct: int,
                 note: str | None) -> dict:
    g = _load_goal(db, goal_id)
    if g.owner_id != me.id and not can_manage(db, me, g.owner_id):
        raise HTTPException(403, "Only the owner or a manager can check in")
    c = GoalCheckin(goal_id=g.id, by_user_id=me.id,
                    progress_pct=max(0, min(100, progress_pct)),
                    note=(note.strip() if note and note.strip() else None))
    db.add(c); db.commit(); db.refresh(c)
    return checkin_out(c)
