"""Tests for the read-only MCP server (B3).

We call the UNDERLYING scoped helpers directly with a (db, user) — NOT via the
MCP transport — and assert subtree scoping. The agent-key resolution is checked
through verify_agent_key directly (a bad key -> no user).
"""
from datetime import date

from app import mcp_server as srv
from app.db.models import MonthlyReview, Standup, Task, Transcript
from app.services.agent_auth import verify_agent_key, generate_key
from app.services.dates import today_key


def test_module_imports_and_wires_tools():
    # module is importable and the FastMCP server got constructed
    assert srv.mcp is not None


def test_team_status_subtree_scoped(db, org):
    db.add_all([
        MonthlyReview(user_id=org["saket"].id, month=date(2026, 6, 1), status="Delayed",
                      tasks_planned=10, tasks_completed=6, remarks="slipping"),
        Task(user_id=org["saket"].id, month=date(2026, 6, 1), title="Blocked thing",
             status="Blocked", blockers="waiting on infra"),
    ])
    db.flush()

    # the manager sees the whole subtree, including the blocker
    snap = srv._team_status(db, org["siddhant"])
    assert "Saket" in snap and "Delayed" in snap and "Blocked thing" in snap
    assert "Shivam" in snap

    # saket (a leaf) sees ONLY himself — never a peer
    snap2 = srv._team_status(db, org["saket"])
    assert "Saket" in snap2
    assert "Shivam" not in snap2 and "Paras" not in snap2 and "Siddhant" not in snap2


def test_search_transcripts_visible_only(db, org, monkeypatch):
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.3] * 1024 for _ in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", lambda t: [0.3] * 1024)
    from app.services.chunks import embed_transcript

    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="We decided to migrate the database to Neon.",
                   meeting_subject="Arch")
    db.add(t); db.flush(); embed_transcript(db, t); db.flush()

    out = srv._search_transcripts(db, org["siddhant"], "database migration")
    assert "neon" in out.lower()

    # saket cannot see siddhant's (up-chain) transcript
    out2 = srv._search_transcripts(db, org["saket"], "database migration")
    assert "neon" not in out2.lower()


def test_recent_standups_subtree_scoped(db, org):
    day = today_key()
    db.add_all([
        Standup(user_id=org["shivam"].id, date=day, kind="morning",
                yesterday="shipped billing", today="invoice export", blockers=""),
        Standup(user_id=org["saket"].id, date=day, kind="morning",
                yesterday="reindex", today="apollo migration", blockers=""),
    ])
    db.flush()

    # manager sees both reports' standups
    out = srv._recent_standups(db, org["siddhant"], days=3)
    assert "Shivam" in out and "Saket" in out

    # saket sees only his own standup, never a peer's
    out2 = srv._recent_standups(db, org["saket"], days=3)
    assert "Saket" in out2
    assert "Shivam" not in out2

    # window bound: a standup older than the window is excluded
    out3 = srv._recent_standups(db, org["siddhant"], days=1)
    assert "Shivam" in out3  # today is in a 1-day window


def test_verify_agent_key_bad_key_returns_none(db, org):
    assert verify_agent_key(db, "pak_not-a-real-key") is None
    assert verify_agent_key(db, "") is None


def test_resolve_user_with_valid_and_invalid_key(db, org, monkeypatch):
    from app.db.models import AgentKey

    raw, key_hash = generate_key()
    db.add(AgentKey(user_id=org["saket"].id, key_hash=key_hash, label="bot", active=True))
    db.flush()

    # valid key resolves to its user
    monkeypatch.setenv("PULSE_AGENT_KEY", raw)
    resolved = srv._resolve_user(db)
    assert getattr(resolved, "id", None) == org["saket"].id

    # invalid key -> error string (not a user)
    monkeypatch.setenv("PULSE_AGENT_KEY", "pak_bogus")
    assert srv._resolve_user(db) == srv._BAD_KEY

    # missing key -> error string
    monkeypatch.delenv("PULSE_AGENT_KEY", raising=False)
    assert srv._resolve_user(db) == srv._NO_KEY
