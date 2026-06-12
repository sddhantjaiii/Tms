"""Rollup service (B2 owns the bodies).

Locked signature — do not change the shape; callers/scheduler depend on it.
"""
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agents.rollup import summarize_team_day
from app.core.rbac import visible_user_ids
from app.db.models import Rollup, Standup, TalkingPoint, User, utcnow


def _report_ids(db: Session, manager: User) -> list:
    """The manager's reports = their subtree minus themselves (strictly downward)."""
    return [uid for uid in visible_user_ids(db, manager) if uid != manager.id]


def generate_rollup(db: Session, manager: User, day: date, kind: str = "evening") -> Rollup:
    """Summarize the manager's team's standups for `day` into a draft Rollup,
    upsert it (manager_id, roll_date, kind), and surface each blocker as a
    Phase-3 TalkingPoint (deduped on owner/with_user/source_id)."""
    report_ids = _report_ids(db, manager)
    standups: list[Standup] = []
    if report_ids:
        standups = list(db.execute(
            select(Standup)
            .where(Standup.user_id.in_(report_ids), Standup.date == day)
            .order_by(Standup.created_at)
        ).scalars().all())

    # name lookup for the reports who have standups
    user_ids = {s.user_id for s in standups}
    users = {u.id: u for u in db.execute(
        select(User).where(User.id.in_(user_ids))
    ).scalars().all()} if user_ids else {}

    member_names: list[str] = []
    blocks: list[str] = []
    for s in standups:
        name = users[s.user_id].name if s.user_id in users else "Unknown"
        if name not in member_names:
            member_names.append(name)
        parts = []
        if s.yesterday:
            parts.append(f"Did: {s.yesterday}")
        if s.today:
            parts.append(f"Plan: {s.today}")
        if s.blockers:
            parts.append(f"Blockers: {s.blockers}")
        blocks.append(f"### {name}\n" + ("\n".join(parts) if parts else "(no update)"))
    team_text = "\n\n".join(blocks)

    summary = summarize_team_day(team_text, member_names)
    source_ids = [str(s.id) for s in standups]

    roll = db.execute(
        select(Rollup).where(
            Rollup.manager_id == manager.id,
            Rollup.roll_date == day,
            Rollup.kind == kind,
        )
    ).scalars().first()
    if roll is None:
        roll = Rollup(manager_id=manager.id, roll_date=day, kind=kind,
                      summary_md=summary.summaryMd, source_standup_ids=source_ids,
                      status="draft")
        db.add(roll)
    else:
        # re-gen overwrites the draft summary + sources (don't clobber an approval)
        roll.summary_md = summary.summaryMd
        roll.source_standup_ids = source_ids

    # blockers -> talking points the manager raises with that report, deduped on
    # (owner, with_user, source_id) so re-generating the rollup doesn't duplicate
    for s in standups:
        blocker = (s.blockers or "").strip()
        if not blocker:
            continue
        existing = db.execute(
            select(TalkingPoint).where(
                TalkingPoint.owner_id == manager.id,
                TalkingPoint.with_user_id == s.user_id,
                TalkingPoint.source_id == str(s.id),
            )
        ).scalars().first()
        if existing:
            continue
        db.add(TalkingPoint(owner_id=manager.id, with_user_id=s.user_id, body=blocker,
                            source_type="blocker", source_id=str(s.id)))

    db.commit()
    db.refresh(roll)
    return roll


def approve_rollup(db: Session, roll: Rollup, summary_md: str | None = None) -> Rollup:
    """Mark a draft rollup approved, optionally replacing the edited summary."""
    if summary_md is not None and summary_md.strip():
        roll.summary_md = summary_md.strip()
    roll.status = "approved"
    roll.approved_at = utcnow()
    db.commit()
    db.refresh(roll)
    return roll
