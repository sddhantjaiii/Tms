import pytest
from datetime import date
from tests.conftest import login

@pytest.fixture
def connected(client, org, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    from datetime import timedelta
    from app.db.models import utcnow
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("tok"), refresh_token_enc=encrypt("ref"),
                       status="connected", expires_at=utcnow() + timedelta(hours=1)))
    db.flush()
    return org

def test_sync_ingests_new_meetings(client, connected, db, monkeypatch):
    monkeypatch.setattr("app.services.sync.graph.list_recent_transcripts",
                        lambda token, days=3: [{
                            "subject": "Standup", "start": "2026-06-13T09:00:00",
                            "meetingId": "m1", "transcriptId": "t1"}])
    monkeypatch.setattr("app.services.sync.graph.fetch_transcript_text",
                        lambda token, m, t: "Saket: did the eval suite today.")
    monkeypatch.setattr("app.services.sync.ingest_transcript",
                        lambda db, **kw: {"meetingId": "x", "proposalCount": 1, "chunkCount": 1})
    login(client, "siddhant")
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 1

def test_sync_skips_already_seen(client, connected, db, monkeypatch):
    from app.db.models import Meeting
    # dedup key is meetingId:transcriptId (per-transcript, not per-series)
    db.add(Meeting(owner_id=connected["siddhant"].id, graph_event_id="m1:t1", subject="Standup"))
    db.flush()
    monkeypatch.setattr("app.services.sync.graph.list_recent_transcripts",
                        lambda token, days=3: [{"subject": "Standup",
                            "start": "2026-06-13T09:00:00", "meetingId": "m1", "transcriptId": "t1"}])
    called = {"n": 0}
    def fake_fetch(*a, **k):
        called["n"] += 1; return "x"
    monkeypatch.setattr("app.services.sync.graph.fetch_transcript_text", fake_fetch)
    login(client, "siddhant")
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 0 and called["n"] == 0  # skipped, never fetched


def test_sync_ingests_later_occurrence_of_same_series(client, connected, db, monkeypatch):
    # same meetingId (recurring series), different transcriptId → must ingest
    from app.db.models import Meeting
    db.add(Meeting(owner_id=connected["siddhant"].id, graph_event_id="m1:t1", subject="Standup"))
    db.flush()
    monkeypatch.setattr("app.services.sync.graph.list_recent_transcripts",
                        lambda token, days=3: [{"subject": "Standup",
                            "start": "2026-06-14T09:00:00", "meetingId": "m1", "transcriptId": "t2"}])
    monkeypatch.setattr("app.services.sync.graph.fetch_transcript_text",
                        lambda token, m, t: "Saket: standup day two.")
    monkeypatch.setattr("app.services.sync.ingest_transcript",
                        lambda db, **kw: {"meetingId": "x", "proposalCount": 1, "chunkCount": 1})
    login(client, "siddhant")
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 1

def test_sync_requires_connection(client, org):
    login(client, "siddhant")  # no integration row
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 0 and "not connected" in res["error"]

def test_member_cannot_sync(client, org):
    login(client, "saket")
    assert client.post("/api/integrations/microsoft/sync").status_code == 403
