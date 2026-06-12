import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")


@needs_aws
@pytest.mark.bedrock
def test_recognition_detect_finds_a_kudos():
    from app.agents.recognition_detect import detect_recognitions
    transcript = (
        "Siddhant: quick standup. Hari, anything to flag?\n"
        "Hari Om: I noticed the CI/CD pipeline broke right before the release last night, "
        "so I jumped on at 2am and fixed it so we could ship on time. No blockers today.\n"
        "Saket: nice, that saved us. I finished the eval suite.")
    items = detect_recognitions(transcript, ["Siddhant", "Hari Om", "Saket"])
    assert items, "expected at least one detected kudos"
    hari = [k for k in items if "hari" in k.memberName.lower()]
    assert hari, f"expected a kudos for Hari, got {[k.memberName for k in items]}"
    assert hari[0].valueKey in {"community", "ownership", "be_bold", "velocity",
                                "customer_first", "people"}
    assert "2am" in hari[0].quote.lower() or "pipeline" in hari[0].quote.lower()


@needs_aws
@pytest.mark.bedrock
def test_copilot_awards_a_badge_from_chat(client, org, db):
    from tests.conftest import login, seed_values
    seed_values(db)
    login(client, "siddhant")  # manages shivam
    res = client.post("/api/chat", json={
        "message": "Recognize Shivam with an Ownership badge — he owned the migration "
                   "end to end and shipped it clean."}).json()
    assert any(tc["tool"] == "award_badge" for tc in res["toolCalls"])
    # the award now exists, issued (siddhant manages shivam, standard tier)
    awards = client.get(f"/api/awards?toUserId={org['shivam'].id}").json()
    assert any(a["valueKey"] == "ownership" and a["source"] == "copilot" for a in awards)
