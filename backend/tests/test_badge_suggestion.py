import pytest
from sqlalchemy import select
from tests.conftest import login, seed_values
from app.agents.classify import Classification
from app.agents.extraction import StandupExtraction
from app.agents.recognition_detect import DetectedKudos
from app.db.models import BadgeAward


@pytest.fixture
def fake_ai(monkeypatch):
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda subject, att, snip: Classification(
                            classification="standup", reason="x"))
    monkeypatch.setattr("app.services.ingest.extract_from_transcript",
                        lambda *a, **k: StandupExtraction(
                            summary="s", entries=[], taskUpdates=[], newTasks=[]))
    monkeypatch.setattr("app.services.ingest.detect_recognitions",
                        lambda raw, names: [DetectedKudos(
                            memberName="Saket", valueKey="ownership",
                            note="Unblocked the deploy pipeline single-handedly",
                            quote="Saket: I stayed late and fixed the broken deploy for everyone")])
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.1] * 1024 for _ in texts])


def imp(client):
    body = {"rawText": "Saket: I stayed late and fixed the broken deploy for everyone",
            "subject": "Standup", "meetingDate": "2026-06-13"}
    return client.post("/api/meetings/import", data=body, files={"file": ("e.txt", b"")})


def test_ingest_emits_badge_suggestion(client, db, org, fake_ai):
    seed_values(db)
    login(client, "siddhant")
    res = imp(client).json()
    assert res["classification"] == "standup"
    pend = client.get("/api/assistant/proposals?status=pending").json()
    sug = [p for p in pend if p["kind"] == "badge_suggestion"]
    assert sug, "expected a badge_suggestion proposal"
    p = sug[0]
    assert p["payload"]["toMemberName"] == "Saket"
    assert p["payload"]["valueKey"] == "ownership"
    assert p["payload"]["evidenceQuote"]


def test_approving_badge_suggestion_issues_award(client, db, org, fake_ai):
    seed_values(db)
    login(client, "siddhant")
    imp(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    sug = next(p for p in pend if p["kind"] == "badge_suggestion")
    res = client.post(f"/api/assistant/proposals/{sug['id']}/approve")
    assert res.status_code == 200, res.text

    award = db.execute(select(BadgeAward)
                       .where(BadgeAward.to_user_id == org["saket"].id)).scalars().first()
    assert award is not None
    assert award.source == "ai"
    assert award.value.key == "ownership"
    assert award.evidence["quote"] == "Saket: I stayed late and fixed the broken deploy for everyone"
    assert award.evidence["sourceType"] == "transcript"
    # siddhant manages saket + standard value → auto-issued
    assert award.status == "issued"
