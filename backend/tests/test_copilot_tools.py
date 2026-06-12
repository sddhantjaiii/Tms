import types
from tests.conftest import login  # noqa
from app.agents import copilot_tools as ct


def _ctx(db, user):
    # mimic strands ToolContext: .invocation_state is a dict
    return types.SimpleNamespace(invocation_state={"db": db, "user": user})


def test_record_private_note_writes_scoped(db, org):
    from app.db.models import PrivateNote
    from sqlalchemy import select
    out = ct._record_private_note("Shivam", "not pulling weight", False, _ctx(db, org["siddhant"]))
    assert "recorded" in out.lower()
    n = db.execute(select(PrivateNote).where(PrivateNote.subject_id == org["shivam"].id)).scalar_one()
    assert n.author_id == org["siddhant"].id and n.created_via == "chat"

def test_record_private_note_refuses_unmanaged(db, org):
    out = ct._record_private_note("Shivam", "x", False, _ctx(db, org["saket"]))
    assert "can only" in out.lower() or "manage" in out.lower()

def test_record_private_note_unknown_name(db, org):
    out = ct._record_private_note("Nobody", "x", False, _ctx(db, org["siddhant"]))
    assert "couldn't find" in out.lower() or "no team member" in out.lower()

def test_team_snapshot_scoped(db, org):
    from app.db.models import MonthlyReview, Task
    from datetime import date
    db.add_all([
        MonthlyReview(user_id=org["saket"].id, month=date(2026, 6, 1), status="Delayed",
                      tasks_planned=10, tasks_completed=6, remarks="slipping"),
        Task(user_id=org["saket"].id, month=date(2026, 6, 1), title="Blocked thing",
             status="Blocked", blockers="waiting on infra"),
    ])
    db.flush()
    snap = ct._team_snapshot(_ctx(db, org["siddhant"]))
    assert "Saket" in snap and "Delayed" in snap and "Blocked thing" in snap
    # saket (leaf) sees only himself
    snap2 = ct._team_snapshot(_ctx(db, org["saket"]))
    assert "Shivam" not in snap2

def test_add_talking_point_tool(db, org):
    from app.db.models import TalkingPoint
    from sqlalchemy import select
    out = ct._add_talking_point("Satish", "discuss raise", _ctx(db, org["siddhant"]))
    assert "added" in out.lower()
    t = db.execute(select(TalkingPoint).where(TalkingPoint.owner_id == org["siddhant"].id)).scalar_one()
    assert t.with_user_id == org["satish"].id

def test_search_transcripts_tool_scoped(db, org, monkeypatch):
    from app.db.models import Transcript
    from datetime import date
    monkeypatch.setattr("app.services.chunks.embed_batch", lambda texts: [[0.3] * 1024 for _ in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", lambda t: [0.3] * 1024)
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="We decided to migrate the database to Neon.", meeting_subject="Arch")
    db.add(t); db.flush(); embed_transcript(db, t); db.flush()
    out = ct._search_transcripts("database migration", _ctx(db, org["siddhant"]))
    assert "neon" in out.lower()
    # saket can't see siddhant's transcript
    assert "neon" not in ct._search_transcripts("database migration", _ctx(db, org["saket"])).lower()
