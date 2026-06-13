"""Read-only MCP server (B3).

Exposes a handful of READ-ONLY tools over the Pulse data, each scoped to the
caller's subtree. Identity comes from an agent key in the ``PULSE_AGENT_KEY``
environment variable, resolved via :func:`agent_auth.verify_agent_key` to a
User, then scoped by :func:`visible_user_ids` — the agent can never reach
outside its own subtree.

The scoped logic lives in plain functions ``_team_status(db, user)`` /
``_search_transcripts(db, user, query)`` / ``_recent_standups(db, user, days)``
so they're unit-testable with a (db, user) directly. The ``@mcp.tool`` wrappers
just open a fresh SessionLocal, resolve the key -> user, run the scoped helper,
and close the session.

Guarded so the module imports even if ``mcp`` were absent (it's present).
"""
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import visible_user_ids
from app.db.models import Standup, Transcript, User
from app.services.agent_auth import verify_agent_key
from app.services.chunks import search_chunks
from app.services.dates import shift_date, today_key

try:  # guard the import so the module stays importable even without mcp
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("pulse")
except Exception:  # pragma: no cover - mcp is present in this project
    FastMCP = None  # type: ignore[assignment]
    mcp = None  # type: ignore[assignment]


_NO_KEY = "No agent key configured. Set PULSE_AGENT_KEY."
_BAD_KEY = "Invalid agent key."


# ---- plain scoped helpers (unit-testable with a db + user) ----

def _team_status(db: Session, user: User) -> str:
    """Subtree members + this-month review status + open blockers.

    Mirrors copilot_tools._team_snapshot but takes an explicit (db, user) so it
    can run outside a strands ToolContext."""
    from app.db.models import MonthlyReview, Task  # local import: same set as copilot_tools
    from app.services.dates import month_key

    ids = visible_user_ids(db, user)
    members = db.execute(
        select(User).where(User.id.in_(ids), User.active).order_by(User.name)
    ).scalars().all()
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


def _search_transcripts(db: Session, user: User, query: str) -> str:
    """Semantic search over the user's VISIBLE transcripts only."""
    ids = visible_user_ids(db, user)
    tids = list(db.execute(
        select(Transcript.id).where(Transcript.uploader_id.in_(ids))).scalars())
    hits = search_chunks(db, query, tids, limit=5)
    if not hits:
        return "No relevant meeting transcripts found."
    return "\n\n".join(
        f"[{h['subject'] or 'meeting'} · {h['meetingDate']}]\n{h['text']}" for h in hits)


def _recent_standups(db: Session, user: User, days: int = 3) -> str:
    """Subtree standups within the trailing `days`-day window (inclusive)."""
    ids = visible_user_ids(db, user)
    today = today_key()
    since = shift_date(today, -(max(days, 1) - 1))
    rows = db.execute(
        select(Standup).where(Standup.user_id.in_(ids),
                              Standup.date >= since, Standup.date <= today)
        .order_by(Standup.date.desc(), Standup.kind)
    ).scalars().all()
    if not rows:
        return f"No standups in the last {days} day(s)."
    names = {u.id: u.name for u in db.execute(
        select(User).where(User.id.in_(ids))).scalars()}
    lines = [f"Standups (last {days} day(s), {len(rows)}):"]
    for s in rows:
        who = names.get(s.user_id, "?")
        parts = [f"{who} · {s.date.isoformat()} {s.kind}"]
        if s.yesterday:
            parts.append(f"  yesterday: {s.yesterday}")
        if s.today:
            parts.append(f"  today: {s.today}")
        if s.blockers:
            parts.append(f"  blockers: {s.blockers}")
        lines.append("\n".join(parts))
    return "\n".join(lines)


# ---- key resolution + session plumbing ----

def _resolve_user(db: Session) -> User | str:
    """Resolve PULSE_AGENT_KEY -> User, or an error string the tool returns."""
    raw = os.environ.get("PULSE_AGENT_KEY", "")
    if not raw:
        return _NO_KEY
    user = verify_agent_key(db, raw)
    if user is None:
        return _BAD_KEY
    return user


def _run_scoped(fn) -> str:
    """Open a fresh SessionLocal, resolve the agent key -> user, run `fn(db, user)`,
    and always close the session. Returns an error string on a missing/invalid key."""
    from app.db.base import SessionLocal

    db = SessionLocal()
    try:
        user = _resolve_user(db)
        if isinstance(user, str):
            return user
        return fn(db, user)
    finally:
        db.close()


# ---- MCP tool wrappers (each opens a fresh session, resolves the key, scopes) ----

if mcp is not None:

    @mcp.tool()
    def team_status() -> str:
        """The caller's team status: each subtree member's monthly review status,
        task completion, and any open blockers. Read-only."""
        return _run_scoped(_team_status)

    @mcp.tool()
    def search_transcripts(query: str) -> str:
        """Search the caller's visible meeting-transcript history semantically and
        return the most relevant excerpts. Read-only.

        Args:
            query: what to search for
        """
        return _run_scoped(lambda db, user: _search_transcripts(db, user, query))

    @mcp.tool()
    def recent_standups(days: int = 3) -> str:
        """The caller's subtree standups over the last `days` days (default 3).
        Read-only.

        Args:
            days: trailing window size in days
        """
        return _run_scoped(lambda db, user: _recent_standups(db, user, days))


if __name__ == "__main__":
    mcp.run()
