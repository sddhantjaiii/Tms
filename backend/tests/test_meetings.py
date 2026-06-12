import pytest
from tests.conftest import login
from app.agents.classify import Classification
from app.agents.extraction import StandupExtraction, StandupEntry, NewTaskOut
from app.agents.project_extract import DetectedProject

@pytest.fixture
def fake_ai(monkeypatch):
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda subject, att, snip: Classification(
                            classification="standup", reason="x"))
    monkeypatch.setattr("app.services.ingest.extract_from_transcript",
                        lambda *a, **k: StandupExtraction(
                            summary="s",
                            entries=[StandupEntry(memberName="Saket", yesterday="eval",
                                                  today="ft", blockers="")],
                            taskUpdates=[], newTasks=[NewTaskOut(memberName="Saket",
                                                                 taskTitle="New thing")]))
    monkeypatch.setattr("app.services.ingest.detect_new_project",
                        lambda raw: DetectedProject(isNewProject=False))
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.1] * 1024 for _ in texts])

def imp(client, **kw):
    body = {"rawText": "Saket: did eval, doing fine-tuning", "subject": "Standup",
            "meetingDate": "2026-06-13"} | kw
    return client.post("/api/meetings/import", data=body, files={"file": ("e.txt", b"")})

def test_member_cannot_import(client, org, fake_ai):
    login(client, "saket")
    assert imp(client).status_code == 403

def test_import_creates_meeting_classified_with_proposals(client, org, fake_ai):
    login(client, "siddhant")
    res = imp(client).json()
    assert res["classification"] == "standup"
    assert res["proposalCount"] == 2  # 1 standup + 1 new task
    assert res["chunkCount"] >= 1
    meetings = client.get("/api/meetings").json()
    assert meetings and meetings[0]["classification"] == "standup"
    assert meetings[0]["hasTranscript"] is True

def test_meeting_detail_scoped(client, org, fake_ai):
    login(client, "siddhant")
    mid = imp(client).json()["meetingId"]
    assert client.get(f"/api/meetings/{mid}").status_code == 200
    login(client, "saket")
    assert client.get(f"/api/meetings/{mid}").status_code == 404

def test_project_meeting_makes_new_project_proposal(client, org, monkeypatch, fake_ai):
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda s, a, sn: Classification(classification="project", reason="x"))
    monkeypatch.setattr("app.services.ingest.detect_new_project",
                        lambda raw: DetectedProject(isNewProject=True, name="Dash",
                                                    description="metrics"))
    login(client, "siddhant")
    res = imp(client, subject="Kickoff").json()
    assert res["classification"] == "project" and res["proposalCount"] == 1
    pend = client.get("/api/assistant/proposals?status=pending").json()
    assert any(p["kind"] == "new_project" for p in pend)


def test_import_empty_body_400(client, org, fake_ai):
    login(client, "siddhant")
    res = client.post("/api/meetings/import",
                      data={"rawText": "", "subject": "S", "meetingDate": "2026-06-13"},
                      files={"file": ("e.txt", b"")})
    assert res.status_code == 400
