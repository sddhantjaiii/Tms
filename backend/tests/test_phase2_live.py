import os
import pytest
from datetime import date

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

STANDUP = ("Siddhant: Morning standup. Saket?\n"
           "Saket: Yesterday I finished the model evaluation suite, all baselines done. "
           "Today I start the fine-tuning scripts. No blockers.\n"
           "Shivam: CI/CD pipeline migration is fully done. Today cloud architecture, "
           "but I'm blocked on the networking team for VPC peering approval.")


@needs_aws
@pytest.mark.bedrock
def test_live_ingest_classifies_extracts_embeds_and_searches(db, org):
    from app.services.ingest import ingest_transcript
    from app.services.chunks import search_chunks
    from app.db.models import Transcript
    from sqlalchemy import select
    res = ingest_transcript(db, owner=org["siddhant"], raw_text=STANDUP,
                            subject="Morning Standup", meeting_date=date(2026, 6, 13))
    db.flush()
    assert res["classification"] == "standup"
    assert res["proposalCount"] >= 2
    assert res["chunkCount"] >= 1
    tids = list(db.execute(select(Transcript.id).where(
        Transcript.uploader_id == org["siddhant"].id)).scalars())
    hits = search_chunks(db, "what is blocking the networking work?", tids)
    assert hits and "vpc" in hits[0]["text"].lower()
