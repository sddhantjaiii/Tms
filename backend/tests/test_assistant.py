import pytest
from tests.conftest import login
from app.agents.classify import Classification
from app.agents.extraction import (NewTaskOut, StandupEntry, StandupExtraction,
                                   TaskUpdateOut)

FAKE = StandupExtraction(
    summary="Team is on track.",
    entries=[StandupEntry(memberName="Saket", yesterday="eval suite",
                          today="fine-tuning", blockers="")],
    taskUpdates=[],
    newTasks=[NewTaskOut(memberName="Saket", taskTitle="Fine-tuning scripts")],
)

@pytest.fixture
def fake_ai(monkeypatch):
    # The paste path now routes through app.services.ingest, so the AI bits live
    # there (classify/extract/recognition/embed). Digest stays on assistant.
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda subject, att, snip: Classification(
                            classification="standup", reason="x"))
    monkeypatch.setattr("app.services.ingest.extract_from_transcript",
                        lambda *a, **k: FAKE)
    monkeypatch.setattr("app.services.ingest.detect_recognitions",
                        lambda raw, names: [])
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.1] * 1024 for _ in texts])
    monkeypatch.setattr("app.api.assistant.generate_digest", lambda ctx: "DIGEST TEXT")

def post_transcript(client):
    # Form+File endpoint → multipart; dummy empty file is ignored because
    # rawText is non-empty (source stays "paste").
    return client.post("/api/assistant/transcripts", data={
        "rawText": "Saket: did eval suite, starting fine-tuning",
        "kind": "morning", "meetingDate": "2026-06-12", "subject": "Standup"},
        files={"file": ("empty.txt", b"")})

def test_member_cannot_process_transcripts(client, org, fake_ai):
    login(client, "saket")
    assert post_transcript(client).status_code == 403

def test_process_creates_proposals(client, org, fake_ai):
    login(client, "siddhant")
    res = post_transcript(client)
    assert res.status_code == 200
    body = res.json()
    assert body["proposalCount"] == 2  # 1 standup + 1 new task
    pend = client.get("/api/assistant/proposals?status=pending").json()
    kinds = sorted(p["kind"] for p in pend)
    assert kinds == ["new_task", "standup"]
    assert all(p["userName"] == "Saket" for p in pend)  # fuzzy-matched

def test_approve_standup_proposal_writes_standup(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    standup = next(p for p in pend if p["kind"] == "standup")
    res = client.post(f"/api/assistant/proposals/{standup['id']}/approve")
    assert res.status_code == 200
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert rows and rows[0]["source"] == "ai"

def test_approve_new_task_creates_task(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    nt = next(p for p in pend if p["kind"] == "new_task")
    client.post(f"/api/assistant/proposals/{nt['id']}/approve")
    tasks = client.get("/api/tasks?month=2026-06-01").json()
    assert any(t["title"] == "Fine-tuning scripts" and t["status"] == "In Progress"
               for t in tasks)

def test_reject_proposal(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    res = client.post(f"/api/assistant/proposals/{pend[0]['id']}/reject")
    assert res.status_code == 200

def test_reassign_proposal(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    res = client.post(f"/api/assistant/proposals/{pend[0]['id']}/reassign",
                      json={"userId": str(org["shivam"].id)})
    assert res.status_code == 200

def test_approve_all(client, org, fake_ai):
    login(client, "siddhant")
    tid = post_transcript(client).json()["transcriptId"]
    res = client.post(f"/api/assistant/transcripts/{tid}/approve-all")
    assert res.status_code == 200 and res.json()["approved"] == 2
    assert client.get("/api/assistant/proposals?status=pending").json() == []

def test_digest(client, org, fake_ai):
    login(client, "siddhant")
    res = client.post("/api/assistant/digest")
    assert res.json()["text"] == "DIGEST TEXT"

def test_teams_listing_disabled_message(client, org):
    login(client, "siddhant")
    body = client.get("/api/assistant/teams?days=3").json()
    assert body["items"] == [] and "Microsoft" in body["error"]

def test_recent_transcripts_listing(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    rows = client.get("/api/assistant/transcripts").json()
    assert rows and rows[0]["proposalCount"] == 2 and rows[0]["subject"] == "Standup"
