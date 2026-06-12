import pytest
from sqlalchemy import select
from tests.conftest import login, seed_standups_for_util
from app.agents.rollup import RollupSummary
from app.db.models import Rollup, TalkingPoint
from app.services.dates import today_key


@pytest.fixture
def fake_summary(monkeypatch):
    """Echo the member names + a marker so we can assert citations vs. content."""
    def _fake(team_text, member_names):
        names = ", ".join(member_names) or "none"
        return RollupSummary(summaryMd=f"# Team day\nMembers: {names}\n\n{team_text[:200]}")
    monkeypatch.setattr("app.services.rollup_svc.summarize_team_day", _fake)


def test_generate_draft_cites_source_ids(client, db, org, fake_summary):
    rows = seed_standups_for_util(db, org)
    login(client, "siddhant")
    day = today_key().isoformat()
    res = client.post(f"/api/rollups/generate?date={day}&kind=evening")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "draft"
    assert body["managerId"] == str(org["siddhant"].id)
    assert body["kind"] == "evening"
    # both shivam + saket standups are cited
    cited = set(body["sourceStandupIds"])
    assert cited == {str(r.id) for r in rows}
    assert body["summaryMd"]


def test_blockered_standup_creates_talking_point_no_dup(client, db, org, fake_summary):
    rows = seed_standups_for_util(db, org)  # shivam has a blocker, saket does not
    shivam_standup = next(r for r in rows if r.user_id == org["shivam"].id)
    login(client, "siddhant")
    day = today_key().isoformat()

    client.post(f"/api/rollups/generate?date={day}&kind=evening")
    tps = db.execute(select(TalkingPoint).where(
        TalkingPoint.owner_id == org["siddhant"].id)).scalars().all()
    assert len(tps) == 1
    tp = tps[0]
    assert tp.with_user_id == org["shivam"].id
    assert tp.source_type == "blocker"
    assert tp.source_id == str(shivam_standup.id)
    assert tp.body == shivam_standup.blockers

    # re-generate -> no duplicate talking point
    client.post(f"/api/rollups/generate?date={day}&kind=evening")
    tps2 = db.execute(select(TalkingPoint).where(
        TalkingPoint.owner_id == org["siddhant"].id)).scalars().all()
    assert len(tps2) == 1
    # and only one rollup row (upsert, not insert)
    rolls = db.execute(select(Rollup).where(
        Rollup.manager_id == org["siddhant"].id)).scalars().all()
    assert len(rolls) == 1


def test_approve_sets_approved_and_edits(client, db, org, fake_summary):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    day = today_key().isoformat()
    rid = client.post(f"/api/rollups/generate?date={day}&kind=evening").json()["id"]

    res = client.post(f"/api/rollups/{rid}/approve",
                      json={"summaryMd": "Edited final summary."})
    assert res.status_code == 200, res.text
    assert res.json() == {"ok": True}

    got = client.get(f"/api/rollups?date={day}").json()
    assert len(got) == 1
    r = got[0]
    assert r["status"] == "approved"
    assert r["approvedAt"] is not None
    assert r["summaryMd"] == "Edited final summary."


def test_approve_without_edit_keeps_summary(client, db, org, fake_summary):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    day = today_key().isoformat()
    gen = client.post(f"/api/rollups/generate?date={day}&kind=evening").json()
    rid, original = gen["id"], gen["summaryMd"]

    res = client.post(f"/api/rollups/{rid}/approve")  # no body
    assert res.status_code == 200, res.text
    r = client.get(f"/api/rollups?date={day}").json()[0]
    assert r["status"] == "approved" and r["summaryMd"] == original


def test_non_owner_cannot_approve(client, db, org, fake_summary):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    day = today_key().isoformat()
    rid = client.post(f"/api/rollups/generate?date={day}&kind=evening").json()["id"]

    # satish (siddhant's manager) is a different owner -> 403
    login(client, "satish")
    res = client.post(f"/api/rollups/{rid}/approve", json={"summaryMd": "nope"})
    assert res.status_code == 403


def test_saket_cannot_generate_or_read_managers_rollup(client, db, org, fake_summary):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    day = today_key().isoformat()
    client.post(f"/api/rollups/generate?date={day}&kind=evening")

    # saket is a leaf (no reports) -> cannot generate
    login(client, "saket")
    res = client.post(f"/api/rollups/generate?date={day}&kind=evening")
    assert res.status_code == 403
    # and a manager's rollup never shows up in saket's list (scoped to owner)
    assert client.get(f"/api/rollups?date={day}").json() == []
