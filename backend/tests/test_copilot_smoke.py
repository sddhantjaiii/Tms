import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

@needs_aws
@pytest.mark.bedrock
def test_copilot_records_note_from_natural_language(db, org):
    from app.agents.copilot import run_copilot
    from app.db.models import PrivateNote
    from sqlalchemy import select
    out = run_copilot(db, org["siddhant"],
                      "Make a private note that Shivam was wasting time in standup today.", [])
    db.commit()
    note = db.execute(select(PrivateNote).where(
        PrivateNote.subject_id == org["shivam"].id)).scalar_one_or_none()
    assert note is not None and note.author_id == org["siddhant"].id
    assert any(tc["tool"] == "record_private_note" for tc in out["toolCalls"])

@needs_aws
@pytest.mark.bedrock
def test_copilot_answers_team_status(db, org):
    from app.agents.copilot import run_copilot
    from app.db.models import MonthlyReview
    from datetime import date
    db.add(MonthlyReview(user_id=org["saket"].id, month=date.today().replace(day=1),
                         status="Delayed", tasks_planned=10, tasks_completed=5,
                         remarks="behind on fine-tuning"))
    db.flush()
    out = run_copilot(db, org["siddhant"], "How is Saket doing this month?", [])
    assert "saket" in out["reply"].lower()
    assert any(tc["tool"] == "team_snapshot" for tc in out["toolCalls"])
