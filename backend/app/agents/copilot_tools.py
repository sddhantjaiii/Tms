"""Copilot tools. Every tool re-enforces RBAC from the calling user in
invocation_state — the LLM can never reach outside the caller's subtree."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from strands import tool, ToolContext
from app.core.rbac import can_manage, is_manager, visible_user_ids
from app.db.models import (CompanyValue, MonthlyReview, PrivateNote,
                           TalkingPoint, Task, Transcript, User)
from app.services.audit import log_audit
from app.services.chunks import search_chunks
from app.services.dates import month_key, today_key
from app.services.recognition import create_award


def _ctx_parts(tool_context: ToolContext) -> tuple[Session, User]:
    st = tool_context.invocation_state
    return st["db"], st["user"]


def _resolve_member(db: Session, viewer: User, name: str) -> User | None:
    """Resolve a name to a User within the viewer's visible subtree only.
    Exact match first, then fuzzy first-name match — both scoped to visible_user_ids."""
    ids = visible_user_ids(db, viewer)
    members = db.execute(select(User).where(User.id.in_(ids))).scalars().all()
    n = name.strip().lower()
    for m in members:
        if m.name.lower() == n:
            return m
    for m in members:
        if n in m.name.lower() or m.name.lower().split()[0] == n.split()[0]:
            return m
    return None


def _resolve_any_user(db: Session, name: str) -> User | None:
    """Resolve a name to any User in the system (for RBAC-checked operations)."""
    all_users = db.execute(select(User)).scalars().all()
    n = name.strip().lower()
    for m in all_users:
        if m.name.lower() == n:
            return m
    for m in all_users:
        if n in m.name.lower() or m.name.lower().split()[0] == n.split()[0]:
            return m
    return None


# ---- plain functions (unit-testable) ----

def _record_private_note(subject_name: str, body: str, share_with_manager: bool,
                         tool_context: ToolContext) -> str:
    db, me = _ctx_parts(tool_context)
    # A non-manager can't note anyone — answer generically so they can't probe
    # org membership through the difference between "not found" and "can't manage".
    if not is_manager(db, me):
        return "You can only record private notes about people you manage, and you "\
               "don't manage anyone yet."
    # resolve by name in the full org (can_manage enforces RBAC next)
    subject = _resolve_any_user(db, subject_name)
    if not subject:
        return f"Couldn't find a team member named '{subject_name}' in your team."
    if not can_manage(db, me, subject.id):
        return "You can only record private notes about people you manage."
    n = PrivateNote(author_id=me.id, subject_id=subject.id, body=body.strip(),
                    note_date=today_key(), shared_with_manager=share_with_manager,
                    created_via="chat")
    db.add(n); db.commit(); db.refresh(n)
    # audit parity with the UI path: log the act (via AI), never the body or subject
    log_audit(db, actor=me, via_ai=True, action="note.create", entity="private_note",
              entity_id=str(n.id), detail={"shared": share_with_manager})
    extra = " (shared with your manager)" if share_with_manager else " (private to you)"
    return f"Recorded a private note about {subject.name}{extra}."


def _team_snapshot(tool_context: ToolContext) -> str:
    db, me = _ctx_parts(tool_context)
    ids = visible_user_ids(db, me)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)
                         .order_by(User.name)).scalars().all()
    month = month_key()
    reviews = {r.user_id: r for r in db.execute(
        select(MonthlyReview).where(MonthlyReview.month == month,
                                    MonthlyReview.user_id.in_(ids))).scalars()}
    blockers = db.execute(
        select(Task).where(Task.month == month, Task.user_id.in_(ids),
                           (Task.blockers.isnot(None)) | (Task.status == "Blocked"))
    ).scalars().all()
    lines = [f"Team ({len(members)}):"]
    for m in members:
        r = reviews.get(m.id)
        if r:
            lines.append(f"- {m.name} ({m.role_title}): {r.status}, "
                         f"{r.tasks_completed}/{r.tasks_planned} tasks, "
                         f"score {r.perf_score or 'n/a'}. {r.remarks or ''}")
        else:
            lines.append(f"- {m.name} ({m.role_title}): no review this month")
    if blockers:
        lines.append("Open blockers:")
        owner = {m.id: m.name for m in members}
        for t in blockers:
            lines.append(f"- {owner.get(t.user_id, '?')}: {t.title} — {t.blockers or 'Blocked'}")
    return "\n".join(lines)


def _search_transcripts(query: str, tool_context: ToolContext) -> str:
    db, me = _ctx_parts(tool_context)
    ids = visible_user_ids(db, me)
    tids = list(db.execute(select(Transcript.id)
                           .where(Transcript.uploader_id.in_(ids))).scalars())
    hits = search_chunks(db, query, tids, limit=5)
    if not hits:
        return "No relevant meeting transcripts found."
    return "\n\n".join(
        f"[{h['subject'] or 'meeting'} · {h['meetingDate']}]\n{h['text']}" for h in hits)


def _add_talking_point(with_member_name: str, body: str, tool_context: ToolContext) -> str:
    db, me = _ctx_parts(tool_context)
    target = _resolve_member(db, me, with_member_name)
    if not target:
        # talking points can also be about your own manager, who may be up-chain
        target = db.execute(select(User).where(
            User.id == me.manager_id)).scalar_one_or_none() if me.manager_id else None
        if not target or with_member_name.strip().lower() not in target.name.lower():
            return f"Couldn't find '{with_member_name}'."
    db.add(TalkingPoint(owner_id=me.id, with_user_id=target.id, body=body.strip(),
                        source_type="manual"))
    db.commit()
    return f"Added a talking point for your next 1:1 with {target.name}."


def _award_badge(member_name: str, value_key: str, note: str | None,
                 tool_context: ToolContext) -> str:
    db, me = _ctx_parts(tool_context)
    # resolve by name in the full org (the approval rule enforces RBAC next)
    member = _resolve_any_user(db, member_name)
    if not member:
        return f"Couldn't find a team member named '{member_name}'."
    values = db.execute(select(CompanyValue).where(CompanyValue.active)
                        .order_by(CompanyValue.sort_order)).scalars().all()
    key = value_key.strip().lower()
    value = next((v for v in values if v.key.lower() == key), None)
    if not value:
        keys = ", ".join(v.key for v in values)
        return f"'{value_key}' isn't a valid company value. Valid keys: {keys}."
    award = create_award(db, me, member.id, value, (note or "").strip() or None,
                         "public", source="copilot")
    log_audit(db, actor=me, via_ai=True, action="badge.award", entity="badge_award",
              entity_id=str(award.id), detail={"value": value.key})
    if award.status == "issued":
        return f"Awarded a {value.label} badge to {member.name} — it's been issued."
    return (f"A {value.label} badge for {member.name} has been sent to their manager "
            "for approval.")


# ---- strands tool wrappers ----

@tool(context=True)
def record_private_note(subject_name: str, body: str, share_with_manager: bool,
                        tool_context: ToolContext) -> str:
    """Record a PRIVATE note about a team member you manage. The subject can never
    see it. Set share_with_manager=true only if the user explicitly wants their own
    manager to see this specific note.

    Args:
        subject_name: the team member the note is about
        body: the note content
        share_with_manager: whether to share this note with the caller's manager
    """
    return _record_private_note(subject_name, body, share_with_manager, tool_context)


@tool(context=True)
def team_snapshot(tool_context: ToolContext) -> str:
    """Get a compact status snapshot of the caller's team: each member's monthly
    review status, task completion, score, and any open blockers. Use this to answer
    questions about how the team or a specific member is doing."""
    return _team_snapshot(tool_context)


@tool(context=True)
def search_transcripts(query: str, tool_context: ToolContext) -> str:
    """Search the team's meeting-transcript history semantically and return the most
    relevant excerpts with their meeting subject and date. Use this to answer
    questions about what was said or decided in meetings.

    Args:
        query: what to search for
    """
    return _search_transcripts(query, tool_context)


@tool(context=True)
def add_talking_point(with_member_name: str, body: str, tool_context: ToolContext) -> str:
    """Add an item to the caller's 1:1 agenda with a specific person.

    Args:
        with_member_name: who the 1:1 is with
        body: the talking point
    """
    return _add_talking_point(with_member_name, body, tool_context)


@tool(context=True)
def award_badge(member_name: str, value_key: str, note: str | None,
                tool_context: ToolContext) -> str:
    """Award a company-values recognition badge to a team member. If the caller manages
    the recipient and it's a standard value, the badge is issued immediately; otherwise
    it's routed to the recipient's manager for approval.

    Args:
        member_name: who to recognize
        value_key: the company value key (e.g. customer_first, velocity, ownership)
        note: optional context describing why they earned it
    """
    return _award_badge(member_name, value_key, note, tool_context)


ALL_TOOLS = [record_private_note, team_snapshot, search_transcripts, add_talking_point,
             award_badge]
