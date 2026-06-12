"""B6 — the old Assistant paste path now routes through the shared ingest
pipeline (classify + embed + Meeting row) while still returning the
{ok, transcriptId, proposalCount} the Assistant UI expects, and
recent_transcripts is scoped to the caller's subtree."""
import pytest
from tests.conftest import login
from app.agents.classify import Classification
from app.agents.extraction import NewTaskOut, StandupEntry, StandupExtraction
from app.db.models import Meeting, Transcript


FAKE = StandupExtraction(
    summary="Team is on track.",
    entries=[StandupEntry(memberName="Saket", yesterday="eval suite",
                          today="fine-tuning", blockers="")],
    taskUpdates=[],
    newTasks=[NewTaskOut(memberName="Saket", taskTitle="Fine-tuning scripts")],
)


@pytest.fixture
def fake_ai(monkeypatch):
    # Monkeypatch every AI/AWS touch inside the ingest pipeline so no network /
    # Bedrock call happens. classify -> standup so the extraction branch runs.
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda subject, att, snip: Classification(
                            classification="standup", reason="x"))
    monkeypatch.setattr("app.services.ingest.extract_from_transcript",
                        lambda *a, **k: FAKE)
    monkeypatch.setattr("app.services.ingest.detect_recognitions",
                        lambda raw, names: [])
    monkeypatch.setattr("app.services.ingest.detect_new_project",
                        lambda raw: (_ for _ in ()).throw(
                            AssertionError("standup must not call detect_new_project")))
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.1] * 1024 for _ in texts])


def paste(client, **kw):
    body = {"rawText": "Saket: did eval suite, starting fine-tuning",
            "kind": "morning", "meetingDate": "2026-06-12", "subject": "Standup"} | kw
    return client.post("/api/assistant/transcripts", data=body,
                       files={"file": ("empty.txt", b"")})


def test_paste_creates_meeting_via_ingest(client, org, db, fake_ai):
    login(client, "siddhant")
    res = paste(client)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ok"] is True
    assert body["proposalCount"] == 2  # 1 standup + 1 new task
    tid = body["transcriptId"]

    # ingest created a Meeting row tied to this transcript (not just proposals).
    import uuid
    meeting = db.execute(
        Meeting.__table__.select().where(
            Meeting.transcript_id == uuid.UUID(tid))).first()
    assert meeting is not None
    assert meeting.classification == "standup"
    assert meeting.has_transcript is True
    assert meeting.owner_id == org["siddhant"].id

    # the transcript was embedded + processed, source preserved as paste.
    tr = db.get(Transcript, uuid.UUID(tid))
    assert tr.source == "paste"
    assert tr.processed_at is not None
    assert tr.summary == "Team is on track."

    # proposals are visible through the Assistant UI surface.
    pend = client.get("/api/assistant/proposals?status=pending").json()
    assert sorted(p["kind"] for p in pend) == ["new_task", "standup"]
    assert all(p["userName"] == "Saket" for p in pend)


def test_recent_transcripts_subtree_scoped(client, org, db, fake_ai):
    # siddhant pastes one (uploader = siddhant, inside his own subtree).
    login(client, "siddhant")
    mine_id = paste(client, subject="Mine").json()["transcriptId"]

    # an out-of-subtree transcript uploaded by priti (siddhant's grand-manager)
    # must NOT leak into siddhant's recent list.
    from datetime import date
    outside = Transcript(uploader_id=org["priti"].id, meeting_subject="Outside",
                         meeting_date=date(2026, 6, 12), kind="morning",
                         source="paste", raw_text="priti only")
    db.add(outside)
    db.flush()

    rows = client.get("/api/assistant/transcripts").json()
    subjects = {r["subject"] for r in rows}
    ids = {r["id"] for r in rows}
    assert "Mine" in subjects
    assert mine_id in ids
    assert "Outside" not in subjects
    assert str(outside.id) not in ids
