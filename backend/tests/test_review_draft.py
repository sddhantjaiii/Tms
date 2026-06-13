"""B1 review-draft tests.

draft_review is monkeypatched (at app.api.review_draft.draft_review, the name the
router calls) to ECHO the context_md it receives back as the draft remarks, so a
test can inspect exactly what was gathered into the draft — and, in particular,
assert that a foreign manager's private note never leaks into the context.

Org (from conftest): priti <- satish <- siddhant <- {shivam, saket, paras}.
siddhant manages shivam; saket is shivam's peer (cannot draft for him).
"""
from datetime import date
from types import SimpleNamespace

import pytest

from app.db.models import Feedback, MonthlyReview, PrivateNote, Task
from tests.conftest import login

MONTH = date(2026, 6, 1)


@pytest.fixture
def echo_draft(monkeypatch):
    """Patch the agent so the returned remarks ARE the gathered context_md.
    Records the last context_md for direct inspection."""
    seen: dict = {}

    def fake(context_md: str):
        seen["context_md"] = context_md
        return SimpleNamespace(remarks=context_md, suggestedScore=None,
                               rationale="echo")

    monkeypatch.setattr("app.api.review_draft.draft_review", fake)
    return seen


def test_draft_for_managed_user_returns_draft(client, org, db, echo_draft):
    # feedback TO shivam this month, a task, and the manager's own note
    db.add(Feedback(from_user_id=org["siddhant"].id, to_user_id=org["shivam"].id,
                    type="top_down", body="shipped the billing API on time",
                    created_at=date(2026, 6, 10)))
    db.add(Task(user_id=org["shivam"].id, month=MONTH, title="Invoice export",
                status="Done", percent_complete=100))
    db.add(PrivateNote(author_id=org["siddhant"].id, subject_id=org["shivam"].id,
                       body="strong month, owns his work", note_date=date(2026, 6, 5)))
    db.flush()

    login(client, "siddhant")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["suggestedScore"] is None
    assert body["rationale"] == "echo"
    # echo agent makes remarks == gathered context; the gathered items are present
    assert "shipped the billing API on time" in body["remarks"]
    assert "Invoice export" in body["remarks"]
    assert "strong month, owns his work" in body["remarks"]
    # evidence lists the gathered items with entity/entityId/label
    entities = {e["entity"] for e in body["evidence"]}
    assert {"feedback", "task", "note"} <= entities
    for e in body["evidence"]:
        assert e["entity"] and e["entityId"] and e["label"]


def test_peer_cannot_draft(client, org, db, echo_draft):
    # saket and shivam are peers (both report to siddhant) — saket manages no one
    login(client, "saket")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 403


def test_self_cannot_draft(client, org, db, echo_draft):
    # a user is never their own manager — can_manage(me, me) is False
    login(client, "shivam")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 403


def test_foreign_authored_note_never_enters_context(client, org, db, echo_draft):
    """A note about shivam authored by SOMEONE ELSE (saket) and shared up to
    siddhant is surfaced by visible_notes_about, but must NOT enter the draft
    context — only siddhant's own notes do."""
    # saket reports directly to siddhant and shares a note up: visible to siddhant
    db.add(PrivateNote(author_id=org["saket"].id, subject_id=org["shivam"].id,
                       body="FOREIGN NOTE should never reach the draft",
                       note_date=date(2026, 6, 6), shared_with_manager=True))
    # siddhant's own note about shivam: this one SHOULD appear
    db.add(PrivateNote(author_id=org["siddhant"].id, subject_id=org["shivam"].id,
                       body="MY OWN NOTE about shivam", note_date=date(2026, 6, 7)))
    db.flush()

    login(client, "siddhant")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 200, r.text
    ctx = echo_draft["context_md"]
    assert "MY OWN NOTE about shivam" in ctx
    assert "FOREIGN NOTE" not in ctx
    # and the foreign note is not cited as evidence either
    body = r.json()
    assert all("FOREIGN NOTE" not in e["label"] for e in body["evidence"])
