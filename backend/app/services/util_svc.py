"""Utilization service (B1).

Locked signatures — do not change shapes; callers/scheduler depend on them.

`compute_utilization_for_user` turns a user's standups for a day into
UtilizationSignal rows via the effort analyzer. `derived_allocation`
aggregates a month of those signals into the utilization_out shape.
"""
import uuid
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agents.utilization import analyze_effort
from app.db.models import Project, Standup, User, UtilizationSignal
from app.services.dates import month_key
from app.services.insights import utilization_out


def _standup_text(s: Standup) -> str:
    parts = []
    if s.yesterday:
        parts.append(f"Yesterday: {s.yesterday}")
    if s.today:
        parts.append(f"Today: {s.today}")
    if s.blockers:
        parts.append(f"Blockers: {s.blockers}")
    return "\n".join(parts)


def compute_utilization_for_user(db: Session, user: User, day: date) -> int:
    """Analyze the user's standups for `day`, write UtilizationSignal rows,
    return the number of signals written."""
    standups = db.execute(
        select(Standup).where(Standup.user_id == user.id, Standup.date == day)
        .order_by(Standup.kind)
    ).scalars().all()
    text = "\n\n".join(t for t in (_standup_text(s) for s in standups) if t)
    if not text.strip():
        return 0

    # Visible project names: the user's tasks' projects plus all active projects,
    # so the analyzer can map effort onto known names.
    project_rows = db.execute(select(Project).order_by(Project.name)).scalars().all()
    by_name = {p.name.lower(): p for p in project_rows}
    project_names = [p.name for p in project_rows]

    items = analyze_effort(text, project_names)

    # Replace any prior signals for this user/day so recompute is idempotent.
    existing = db.execute(
        select(UtilizationSignal).where(
            UtilizationSignal.user_id == user.id,
            UtilizationSignal.signal_date == day)
    ).scalars().all()
    for row in existing:
        db.delete(row)

    source_id = standups[0].id if standups else None
    count = 0
    for it in items:
        proj = by_name.get((it.projectName or "").lower())
        db.add(UtilizationSignal(
            user_id=user.id,
            signal_date=day,
            project_id=proj.id if proj else None,
            project_name=it.projectName,
            effort_pct=max(0, min(100, int(it.effortPct))),
            rationale=it.rationale or None,
            source_standup_id=source_id,
        ))
        count += 1
    db.commit()
    return count


def derived_allocation(db: Session, user_id, month) -> dict:
    """Aggregate this month's signals into the utilization_out shape."""
    if isinstance(user_id, str):
        user_id = uuid.UUID(user_id)
    user = db.get(User, user_id)
    mstart = month_key(month)
    mend = _next_month(mstart)

    rows = db.execute(
        select(UtilizationSignal).where(
            UtilizationSignal.user_id == user_id,
            UtilizationSignal.signal_date >= mstart,
            UtilizationSignal.signal_date < mend)
    ).scalars().all()

    # byProject: average effort per project across the days that mention it.
    sums: dict[str, dict] = {}
    days: set = set()
    for r in rows:
        days.add(r.signal_date)
        name = r.project_name or "Unassigned"
        slot = sums.setdefault(name, {"total": 0, "n": 0, "rationale": None})
        slot["total"] += r.effort_pct
        slot["n"] += 1
        if slot["rationale"] is None and r.rationale:
            slot["rationale"] = r.rationale

    by_project = [
        {
            "projectName": name,
            "effortPct": round(slot["total"] / slot["n"]) if slot["n"] else 0,
            "rationale": slot["rationale"],
        }
        for name, slot in sorted(sums.items(), key=lambda kv: -kv[1]["total"])
    ]

    # derivedPct: average of each day's total effort across the days we have
    # signals for (the share of capacity that was actually utilized).
    if days:
        per_day: dict = {}
        for r in rows:
            per_day[r.signal_date] = per_day.get(r.signal_date, 0) + r.effort_pct
        derived_pct = round(sum(per_day.values()) / len(per_day))
    else:
        derived_pct = None

    manual = bool(user.allocation_manual) if user else True
    manual_pct = int(user.allocation_pct) if user else 100

    return utilization_out(
        user_id=user_id, month=mstart, derived_pct=derived_pct,
        manual=manual, manual_pct=manual_pct, by_project=by_project,
        rationale=None,
    )


def _next_month(d: date) -> date:
    y, m = d.year, d.month
    return date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)
