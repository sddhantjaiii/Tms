"""Brief service (B3).

generate_brief gathers the recipient's OWN world — their subtree's standups,
this-month reviews, open blockers, approved rollups for the day, a derived
utilization summary, their OWN private notes, and (if they manage anyone)
people_flags — assembles a context markdown bundle, calls the brief agent, and
upserts the cached Brief with source_refs.

Privacy invariant: the only private notes that ever enter a brief are the ones
the recipient AUTHORED. We pull them through app.services.notes.visible_notes_about
with the recipient as the viewer, which (by its hard invariant) never returns a
foreign note about anyone — a note someone else wrote can never reach the brief.

Locked signatures — do not change shapes; callers/scheduler depend on them.
"""
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.brief import write_brief
from app.core.rbac import visible_user_ids
from app.db.models import (
    Brief,
    MonthlyReview,
    Rollup,
    Standup,
    User,
    utcnow,
)
from app.services.dates import month_key, shift_month, today_key
from app.services.notes import visible_notes_about


def _working_days_back(end: date, n: int) -> list[date]:
    """The `n` most recent working days (Mon-Fri) ending on/before `end`."""
    out: list[date] = []
    d = end
    while len(out) < n:
        if d.weekday() < 5:  # 0=Mon .. 4=Fri
            out.append(d)
        d -= timedelta(days=1)
    return out


def people_flags(db: Session, manager: User) -> list[dict]:
    """Detect attention flags across the people the manager manages (strictly
    downward — never the manager themselves). Returns
    [{userId, userName, flag, detail}].

    Flags:
      - recurring_blocker: the same kind of blocker shows up in >= 3 standups
        over the recent window.
      - velocity_drop: this month's completed-task count is meaningfully below
        last month's (per their monthly reviews).
      - silent: no standup on any of the last 3 working days.
    """
    report_ids = [uid for uid in visible_user_ids(db, manager) if uid != manager.id]
    if not report_ids:
        return []

    reports = db.execute(
        select(User).where(User.id.in_(report_ids))
    ).scalars().all()

    today = today_key()
    window_start = today - timedelta(days=21)
    recent_days = _working_days_back(today, 3)

    standups = db.execute(
        select(Standup)
        .where(Standup.user_id.in_(report_ids))
        .where(Standup.date >= window_start)
        .order_by(Standup.date.desc())
    ).scalars().all()

    by_user: dict = defaultdict(list)
    for s in standups:
        by_user[s.user_id].append(s)

    this_month = month_key(today)
    last_month = shift_month(this_month, -1)
    reviews = db.execute(
        select(MonthlyReview)
        .where(MonthlyReview.user_id.in_(report_ids))
        .where(MonthlyReview.month.in_([this_month, last_month]))
    ).scalars().all()
    rev_by_user: dict = defaultdict(dict)
    for r in reviews:
        rev_by_user[r.user_id][r.month] = r

    flags: list[dict] = []
    for u in reports:
        u_standups = by_user.get(u.id, [])

        # recurring blocker: >= 3 standups whose blockers share a leading keyword
        blocked = [s for s in u_standups if (s.blockers or "").strip()]
        if len(blocked) >= 3:
            buckets: dict = defaultdict(int)
            for s in blocked:
                key = (s.blockers or "").strip().lower().split()[0:4]
                buckets[" ".join(key)] += 1
            top, count = max(buckets.items(), key=lambda kv: kv[1])
            if count >= 3:
                flags.append({
                    "userId": str(u.id), "userName": u.name, "flag": "recurring_blocker",
                    "detail": f"Blocked {count} times recently — recurring around \"{top}\".",
                })
            else:
                # distinct blockers but still chronically blocked
                flags.append({
                    "userId": str(u.id), "userName": u.name, "flag": "recurring_blocker",
                    "detail": f"Blocked in {len(blocked)} of the last few standups.",
                })

        # velocity drop vs last month
        cur = rev_by_user.get(u.id, {}).get(this_month)
        prev = rev_by_user.get(u.id, {}).get(last_month)
        if cur is not None and prev is not None and prev.tasks_completed > 0:
            if cur.tasks_completed < prev.tasks_completed:
                drop = prev.tasks_completed - cur.tasks_completed
                flags.append({
                    "userId": str(u.id), "userName": u.name, "flag": "velocity_drop",
                    "detail": (f"Completed {cur.tasks_completed} this month vs "
                               f"{prev.tasks_completed} last month (down {drop})."),
                })

        # silent: no standup on any of the last 3 working days
        seen_days = {s.date for s in u_standups}
        if not (seen_days & set(recent_days)):
            flags.append({
                "userId": str(u.id), "userName": u.name, "flag": "silent",
                "detail": "No standup in the last 3 working days.",
            })

    return flags


def _md_section(title: str, lines: list[str]) -> str:
    if not lines:
        return ""
    body = "\n".join(f"- {ln}" for ln in lines)
    return f"## {title}\n{body}\n"


def generate_brief(db: Session, recipient: User, day: date, kind: str) -> Brief:
    """Gather the recipient's subtree context, call the brief agent, and upsert
    the cached Brief for (recipient, day, kind)."""
    subtree_ids = visible_user_ids(db, recipient)  # includes recipient
    report_ids = [uid for uid in subtree_ids if uid != recipient.id]
    manages_people = len(report_ids) > 0

    users = db.execute(
        select(User).where(User.id.in_(subtree_ids))
    ).scalars().all()
    name_by_id = {u.id: u.name for u in users}

    source_refs: list[dict] = []
    parts: list[str] = []

    # --- standups for the day (subtree) ---
    standups = db.execute(
        select(Standup)
        .where(Standup.user_id.in_(subtree_ids))
        .where(Standup.date == day)
        .order_by(Standup.kind)
    ).scalars().all()
    standup_lines: list[str] = []
    blocker_lines: list[str] = []
    for s in standups:
        who = name_by_id.get(s.user_id, "Someone")
        bits = []
        if s.yesterday:
            bits.append(f"did: {s.yesterday.strip()}")
        if s.today:
            bits.append(f"next: {s.today.strip()}")
        standup_lines.append(f"{who} ({s.kind}) — " + "; ".join(bits) if bits
                             else f"{who} ({s.kind})")
        if (s.blockers or "").strip():
            blocker_lines.append(f"{who}: {s.blockers.strip()}")
        source_refs.append({"entity": "standup", "entityId": str(s.id),
                            "label": f"{who}'s {s.kind} standup"})
    parts.append(_md_section("Today's standups", standup_lines))
    parts.append(_md_section("Open blockers", blocker_lines))

    # --- this-month reviews (subtree) ---
    this_month = month_key(day)
    reviews = db.execute(
        select(MonthlyReview)
        .where(MonthlyReview.user_id.in_(subtree_ids))
        .where(MonthlyReview.month == this_month)
    ).scalars().all()
    review_lines: list[str] = []
    for r in reviews:
        who = name_by_id.get(r.user_id, "Someone")
        review_lines.append(
            f"{who}: {r.status}, {r.tasks_completed}/{r.tasks_planned} tasks done"
            + (f" — {r.remarks.strip()}" if r.remarks else "")
        )
        source_refs.append({"entity": "review", "entityId": str(r.id),
                            "label": f"{who}'s monthly review"})
    parts.append(_md_section("This month's reviews", review_lines))

    # --- approved rollups for the day (recipient's own, if a manager) ---
    rollups = db.execute(
        select(Rollup)
        .where(Rollup.manager_id == recipient.id)
        .where(Rollup.roll_date == day)
        .where(Rollup.status == "approved")
    ).scalars().all()
    rollup_lines: list[str] = []
    for r in rollups:
        rollup_lines.append((r.summary_md or "").strip()[:1000])
        source_refs.append({"entity": "rollup", "entityId": str(r.id),
                            "label": f"approved {r.kind} rollup"})
    parts.append(_md_section("Approved team rollups", rollup_lines))

    # --- derived utilization summary (subtree) ---
    util_lines: list[str] = []
    for uid in subtree_ids:
        try:
            from app.services.util_svc import derived_allocation
            ua = derived_allocation(db, uid, this_month)
        except Exception:
            ua = None
        if ua and ua.get("derivedPct") is not None:
            who = name_by_id.get(uid, "Someone")
            note = " (manual override)" if ua.get("manual") else ""
            util_lines.append(f"{who}: derived ~{ua['derivedPct']}% effort{note}")
    parts.append(_md_section("Utilization", util_lines))

    # --- recipient's OWN private notes about each report (author == recipient) ---
    # visible_notes_about(recipient, subject) only ever returns notes the
    # recipient authored about that subject (plus notes shared up by a direct
    # report, never a note ABOUT the recipient). We additionally filter to
    # author == recipient so a brief is built ONLY from the recipient's own
    # notes — never a foreign note.
    note_lines: list[str] = []
    for sid in report_ids:
        for n in visible_notes_about(db, recipient, sid):
            if n.author_id != recipient.id:
                continue
            who = name_by_id.get(n.subject_id, "report")
            note_lines.append(f"On {who}: {n.body.strip()}")
            source_refs.append({"entity": "note", "entityId": str(n.id),
                                "label": f"your note on {who}"})
    parts.append(_md_section("Your private notes", note_lines))

    # --- people flags (only if they manage anyone) ---
    if manages_people:
        flags = people_flags(db, recipient)
        flag_lines = [f"{f['userName']} [{f['flag']}]: {f['detail']}" for f in flags]
        parts.append(_md_section("People to watch", flag_lines))

    context_md = (
        f"# Brief for {recipient.name} — {day.isoformat()} ({kind})\n\n"
        + "\n".join(p for p in parts if p)
    ).strip()

    audience = "manager" if manages_people else "individual contributor"
    content = write_brief(context_md, audience)
    content_md = content.contentMd

    # upsert by (recipient, brief_date, kind)
    existing = db.execute(
        select(Brief)
        .where(Brief.recipient_id == recipient.id)
        .where(Brief.brief_date == day)
        .where(Brief.kind == kind)
    ).scalar_one_or_none()
    if existing:
        existing.content_md = content_md
        existing.source_refs = source_refs
        existing.generated_at = utcnow()
        brief = existing
    else:
        brief = Brief(recipient_id=recipient.id, brief_date=day, kind=kind,
                      content_md=content_md, source_refs=source_refs)
        db.add(brief)
    db.commit()
    db.refresh(brief)
    return brief
