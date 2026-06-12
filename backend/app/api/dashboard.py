from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import visible_user_ids
from app.db.models import AuditLog, MonthlyReview, Standup, Task, User
from app.services.dates import shift_month, today_key

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(month: date, db: Session = Depends(get_db),
              me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)
                         .order_by(User.name)).scalars().all()
    today = today_key()
    six_ago = shift_month(month, -5)

    reviews = db.execute(
        select(MonthlyReview).options(joinedload(MonthlyReview.user))
        .where(MonthlyReview.month == month, MonthlyReview.user_id.in_(ids))
    ).scalars().all()
    trend_rows = db.execute(
        select(MonthlyReview).where(MonthlyReview.month >= six_ago,
                                    MonthlyReview.user_id.in_(ids))
    ).scalars().all()
    month_tasks = db.execute(
        select(Task).options(joinedload(Task.user))
        .where(Task.month == month, Task.user_id.in_(ids))
    ).scalars().all()
    todays = db.execute(
        select(Standup).where(Standup.date == today, Standup.user_id.in_(ids))
    ).scalars().all()
    recent_q = select(AuditLog).order_by(desc(AuditLog.created_at))
    # subtree-scope recentAudit the same way as GET /api/audit: a non-admin only
    # sees actions by users in their subtree; admins stay global.
    if not me.is_admin:
        recent_q = recent_q.where(AuditLog.actor_id.in_(ids))
    recent = db.execute(recent_q.limit(8)).scalars().all()

    planned = sum(r.tasks_planned for r in reviews)
    completed = sum(r.tasks_completed for r in reviews)
    scores = [float(r.perf_score) for r in reviews if r.perf_score]

    by_month: dict[str, list[float]] = {}
    for r in trend_rows:
        if r.perf_score:
            by_month.setdefault(r.month.isoformat(), []).append(float(r.perf_score))
    trend = []
    for i in range(5, -1, -1):
        k = shift_month(month, -i)
        arr = by_month.get(k.isoformat())
        trend.append({"month": k.strftime("%b"),
                      "avg": round(sum(arr) / len(arr), 2) if arr else None})

    return {
        "stats": {
            "activeMembers": len(members),
            "avgScore": round(sum(scores) / len(scores), 1) if scores else None,
            "planned": planned, "completed": completed,
            "completionRate": round(completed / planned * 100) if planned else None,
        },
        "reviews": [{
            "userId": str(r.user_id), "userName": r.user.name, "status": r.status,
            "tasksPlanned": r.tasks_planned, "tasksCompleted": r.tasks_completed,
            "remarks": r.remarks,
        } for r in reviews],
        "trend": trend,
        "blockers": [{
            "taskId": str(t.id), "userName": t.user.name, "title": t.title,
            "blockers": t.blockers, "status": t.status,
        } for t in month_tasks if t.blockers or t.status == "Blocked"],
        "standupsToday": {
            "date": today.isoformat(),
            "members": [{
                "id": str(m.id), "name": m.name, "roleTitle": m.role_title,
                "morning": any(s.user_id == m.id and s.kind == "morning" for s in todays),
                "evening": any(s.user_id == m.id and s.kind == "evening" for s in todays),
            } for m in members],
        },
        "recentAudit": [{
            "id": str(a.id), "actorName": a.actor_name, "action": a.action,
            "viaAi": a.via_ai, "createdAt": a.created_at.isoformat(),
        } for a in recent],
    }
