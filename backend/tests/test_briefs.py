"""B3 brief tests.

write_brief is monkeypatched to ECHO the context_md it receives as the brief
content, so a test can inspect exactly what was gathered into a brief — and, in
particular, assert that a foreign private note never leaks into anyone's brief.
"""
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.db.models import PrivateNote, Standup
from app.services.dates import today_key
from tests.conftest import login


@pytest.fixture
def echo_brief(monkeypatch):
    """Patch the agent so the persisted brief content IS the gathered context_md.
    Records the last (context_md, audience) pair for direct inspection."""
    seen: dict = {}

    def fake(context_md: str, audience: str):
        seen["context_md"] = context_md
        seen["audience"] = audience
        return SimpleNamespace(contentMd=context_md)

    monkeypatch.setattr("app.services.brief_svc.write_brief", fake)
    return seen


def _add_standup(db, user, **kw):
    s = Standup(user_id=user.id, date=kw.pop("date", today_key()),
                kind=kw.pop("kind", "morning"), **kw)
    db.add(s)
    db.flush()
    return s


def test_refresh_creates_and_caches_then_get_returns_it(client, org, db, echo_brief):
    _add_standup(db, org["shivam"], yesterday="Shipped billing", today="Invoice export",
                 blockers="Waiting on design")
    login(client, "siddhant")

    r = client.post("/api/brief/refresh?kind=morning")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["recipientId"] == str(org["siddhant"].id)
    assert body["kind"] == "morning"
    assert body["briefDate"] == today_key().isoformat()
    # the echo agent makes content == gathered context; shivam's standup is in it
    assert "Shipped billing" in body["contentMd"]
    assert any(sr["entity"] == "standup" for sr in body["sourceRefs"])

    # GET returns the cached brief (same id), no regeneration needed
    g = client.get("/api/brief?kind=morning")
    assert g.status_code == 200
    cached = g.json()
    assert cached is not None
    assert cached["id"] == body["id"]
    assert cached["contentMd"] == body["contentMd"]


def test_get_returns_null_when_no_brief(client, org, echo_brief):
    login(client, "paras")  # leaf, no brief generated
    r = client.get("/api/brief?kind=evening")
    assert r.status_code == 200
    assert r.json() is None


def test_saket_brief_is_his_own_world(client, org, db, echo_brief):
    # shivam (saket's peer) has a standup; saket manages no one
    _add_standup(db, org["shivam"], yesterday="Shivam private work",
                 today="more shivam work")
    _add_standup(db, org["saket"], yesterday="Saket own work", today="saket plan")
    login(client, "saket")

    r = client.post("/api/brief/refresh?kind=morning")
    assert r.status_code == 200, r.text
    ctx = echo_brief["context_md"]
    # saket sees ONLY himself — never his peer shivam's data
    assert "Saket own work" in ctx
    assert "Shivam private work" not in ctx
    # an IC audience, no people-flags section
    assert echo_brief["audience"] == "individual contributor"
    assert "People to watch" not in ctx


def test_foreign_private_note_never_in_non_authors_brief(client, org, db, echo_brief):
    # siddhant writes a private note ABOUT shivam, then SAKET refreshes his brief.
    # saket is not the author and shivam is not in saket's world — the note body
    # must never appear in saket's brief content/context.
    secret = "SHIVAM IS STRUGGLING WITH DEADLINES"
    db.add(PrivateNote(author_id=org["siddhant"].id, subject_id=org["shivam"].id,
                       body=secret, note_date=today_key(), shared_with_manager=True))
    db.flush()

    login(client, "saket")
    r = client.post("/api/brief/refresh?kind=morning")
    assert r.status_code == 200, r.text
    assert secret not in echo_brief["context_md"]
    assert secret not in r.json()["contentMd"]


def test_managers_own_note_appears_but_foreign_note_does_not(client, org, db, echo_brief):
    # siddhant's OWN note about shivam may enter siddhant's brief; a note authored
    # by SATISH about shivam (even if shared) must never enter siddhant's brief.
    own = "MY OWN NOTE: pair shivam with a mentor"
    foreign = "SATISH NOTE ABOUT SHIVAM"
    db.add(PrivateNote(author_id=org["siddhant"].id, subject_id=org["shivam"].id,
                       body=own, note_date=today_key()))
    db.add(PrivateNote(author_id=org["satish"].id, subject_id=org["shivam"].id,
                       body=foreign, note_date=today_key(), shared_with_manager=True))
    db.flush()

    login(client, "siddhant")
    r = client.post("/api/brief/refresh?kind=morning")
    assert r.status_code == 200, r.text
    ctx = echo_brief["context_md"]
    assert own in ctx
    assert foreign not in ctx


def test_people_flags_detects_recurring_blocker(db, org):
    from app.services.brief_svc import people_flags
    today = today_key()
    # 3+ standups for shivam with the same blocker over the recent window
    for i in range(3):
        d = today - timedelta(days=i)
        db.add(Standup(user_id=org["shivam"].id, date=d, kind="morning",
                       yesterday="x", today="y",
                       blockers="Waiting on the API team to deploy"))
    db.flush()

    flags = people_flags(db, org["siddhant"])
    shivam_flags = [f for f in flags if f["userId"] == str(org["shivam"].id)]
    assert any(f["flag"] == "recurring_blocker" for f in shivam_flags)
    rec = next(f for f in shivam_flags if f["flag"] == "recurring_blocker")
    assert rec["userName"] == "Shivam"
    assert rec["detail"]


def test_people_flags_empty_for_non_manager(db, org):
    from app.services.brief_svc import people_flags
    assert people_flags(db, org["saket"]) == []
