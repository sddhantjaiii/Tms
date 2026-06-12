import os
import pytest
from datetime import date

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")


@needs_aws
@pytest.mark.bedrock
def test_copilot_records_private_note_and_subject_cannot_see_it(client, org, db):
    from tests.conftest import login
    login(client, "siddhant")
    res = client.post("/api/chat", json={
        "message": "Record a private note that Shivam kept arguing in standup and "
                   "didn't finish his hours today."}).json()
    assert any(tc["tool"] == "record_private_note" for tc in res["toolCalls"])
    # author sees it
    seen = client.get(f"/api/notes?subjectId={org['shivam'].id}").json()
    assert seen and "argu" in seen[0]["body"].lower()
    # subject NEVER sees it
    login(client, "shivam")
    assert client.get(f"/api/notes?subjectId={org['shivam'].id}").json() == []


@needs_aws
@pytest.mark.bedrock
def test_copilot_search_cites_transcript(client, org, db):
    from tests.conftest import login
    from app.db.models import Transcript
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="In the architecture review we agreed to migrate to Neon Postgres "
                            "and add pgvector for search.", meeting_subject="Arch Review")
    db.add(t); db.flush(); embed_transcript(db, t); db.commit()
    login(client, "siddhant")
    res = client.post("/api/chat", json={
        "message": "What did we decide about the database in the architecture review?"}).json()
    assert "neon" in res["reply"].lower()
