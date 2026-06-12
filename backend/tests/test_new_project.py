from datetime import date
from tests.conftest import login

def test_approve_new_project_creates_project(client, org, db):
    from app.db.models import AiProposal, Transcript, Project
    from sqlalchemy import select
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="kickoff", kind="other")
    db.add(t); db.flush()
    p = AiProposal(transcript_id=t.id, user_id=org["siddhant"].id, kind="new_project",
                   payload={"name": "Analytics Dashboard",
                            "description": "Realtime metrics dashboard.",
                            "sourceMeetingSubject": "Kickoff"})
    db.add(p); db.flush()
    login(client, "siddhant")
    res = client.post(f"/api/assistant/proposals/{p.id}/approve")
    assert res.status_code == 200
    proj = db.execute(select(Project).where(Project.name == "Analytics Dashboard")).scalar_one_or_none()
    assert proj is not None and "Realtime" in (proj.description or "")

def test_approve_new_project_duplicate_name_is_ok(client, org, db):
    from app.db.models import AiProposal, Transcript, Project
    db.add(Project(name="Existing Proj")); db.flush()
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13), raw_text="x")
    db.add(t); db.flush()
    p = AiProposal(transcript_id=t.id, user_id=org["siddhant"].id, kind="new_project",
                   payload={"name": "Existing Proj", "description": "dup"})
    db.add(p); db.flush()
    login(client, "siddhant")
    # must not 500 on the unique-name collision — proposal still resolves
    assert client.post(f"/api/assistant/proposals/{p.id}/approve").status_code == 200
