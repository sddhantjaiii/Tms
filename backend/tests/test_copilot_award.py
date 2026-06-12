import types
from sqlalchemy import select
from tests.conftest import seed_values  # noqa
from app.agents import copilot_tools as ct
from app.db.models import BadgeAward


def _ctx(db, user):
    # mimic strands ToolContext: .invocation_state is a dict
    return types.SimpleNamespace(invocation_state={"db": db, "user": user})


def test_manager_award_to_report_issues(db, org):
    values = seed_values(db)
    out = ct._award_badge("Shivam", "customer_first", "great client call",
                          _ctx(db, org["siddhant"]))
    assert "issued" in out.lower()
    a = db.execute(select(BadgeAward).where(BadgeAward.to_user_id == org["shivam"].id)).scalar_one()
    assert a.from_user_id == org["siddhant"].id and a.source == "copilot"
    assert a.status == "issued" and a.note == "great client call"
    assert a.value_id == values["customer_first"].id


def test_non_manager_award_does_not_silently_issue(db, org):
    seed_values(db)
    # saket manages no one — awarding a peer must NOT auto-issue
    out = ct._award_badge("Shivam", "velocity", "shipped fast", _ctx(db, org["saket"]))
    a = db.execute(select(BadgeAward).where(
        BadgeAward.from_user_id == org["saket"].id)).scalar_one_or_none()
    if a is not None:
        # an award was created — it must be pending, never silently issued
        assert a.status == "pending"
        assert "approval" in out.lower()
    else:
        # or it was refused — no badge issued either way
        assert "issued" not in out.lower()


def test_unknown_value_key_returns_guidance(db, org):
    seed_values(db)
    out = ct._award_badge("Shivam", "nonexistent", None, _ctx(db, org["siddhant"]))
    assert "valid" in out.lower()
    # lists real value keys to guide the caller
    assert "customer_first" in out
    # no badge was created
    assert db.execute(select(BadgeAward)).first() is None


def test_unknown_member_returns_not_found(db, org):
    seed_values(db)
    out = ct._award_badge("Nobody", "ownership", None, _ctx(db, org["siddhant"]))
    assert "couldn't find" in out.lower()
