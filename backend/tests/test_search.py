import pytest
from datetime import date
from tests.conftest import login

@pytest.fixture
def fake_embed(monkeypatch):
    # deterministic 1024-dim vectors keyed by keyword presence
    def vec_for(t: str):
        base = [0.0] * 1024
        base[0] = 1.0 if "migration" in t.lower() else 0.0
        base[1] = 1.0 if "eval" in t.lower() else 0.0
        base[2] = 0.1
        return base
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [vec_for(t) for t in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", vec_for)

def _seed_transcript_with_chunks(db, uploader, subject, body):
    from app.db.models import Transcript
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=uploader.id, meeting_date=date(2026, 6, 13),
                   raw_text=body, meeting_subject=subject)
    db.add(t); db.flush()
    embed_transcript(db, t); db.flush()
    return t

def test_search_returns_relevant_chunk(client, org, db, fake_embed):
    _seed_transcript_with_chunks(db, org["siddhant"], "Standup",
                                 "Shivam finished the CI/CD migration today.")
    login(client, "siddhant")
    res = client.get("/api/search?q=what about the migration").json()
    assert res and "migration" in res[0]["text"].lower()

def test_search_is_subtree_scoped(client, org, db, fake_embed):
    # transcript uploaded by siddhant (saket's manager) — saket must NOT see it
    _seed_transcript_with_chunks(db, org["siddhant"], "Standup",
                                 "Secret eval results discussed.")
    login(client, "saket")
    assert client.get("/api/search?q=eval").json() == []

def test_search_empty_query_400(client, org, fake_embed):
    login(client, "siddhant")
    assert client.get("/api/search?q=").status_code == 422  # missing/empty query


def test_search_limit_out_of_range_422(client, org, fake_embed):
    login(client, "siddhant")
    assert client.get("/api/search?q=x&limit=-1").status_code == 422
    assert client.get("/api/search?q=x&limit=999").status_code == 422
