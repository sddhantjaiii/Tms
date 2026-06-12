from app.db import models
from app.services.recognition import (
    award_needs_approval, create_award, feedback_out,
)
from tests.conftest import seed_values


def test_phase4_tables_exist():
    t = models.Base.metadata.tables
    assert {"company_values", "badge_awards", "feedback", "feedback_requests"} <= set(t)


def test_company_value_columns():
    c = {col.name for col in models.Base.metadata.tables["company_values"].columns}
    assert {"key", "label", "icon", "color_class", "tier", "active", "sort_order"} <= c


def test_badge_award_columns():
    c = {col.name for col in models.Base.metadata.tables["badge_awards"].columns}
    assert {"from_user_id", "to_user_id", "value_id", "note", "evidence", "status",
            "visibility", "source", "approved_by_id", "issued_at"} <= c


def test_feedback_columns():
    c = {col.name for col in models.Base.metadata.tables["feedback"].columns}
    assert {"from_user_id", "to_user_id", "project_id", "type", "ratings",
            "body", "anonymous"} <= c


def test_feedback_request_columns():
    c = {col.name for col in models.Base.metadata.tables["feedback_requests"].columns}
    assert {"cycle_label", "requester_id", "target_id", "kind", "due_date", "status"} <= c


def test_constants():
    assert models.FEEDBACK_TYPES == ["top_down", "peer", "upward", "kudos"]
    assert models.VALUE_TIERS == ["standard", "leadership"]
    assert models.AWARD_STATUSES == ["pending", "approved", "rejected", "issued"]


def test_manager_to_report_standard_auto_issues(db, org):
    values = seed_values(db)
    # siddhant manages shivam; ownership is a standard value
    assert award_needs_approval(db, org["siddhant"], org["shivam"].id,
                                values["ownership"]) is False


def test_leadership_tier_always_needs_approval(db, org):
    values = seed_values(db)
    # be_bold is leadership tier — even a manager→report award needs approval
    assert award_needs_approval(db, org["siddhant"], org["shivam"].id,
                                values["be_bold"]) is True


def test_peer_award_needs_approval(db, org):
    values = seed_values(db)
    # saket does not manage shivam (siblings) — peer award needs approval
    assert award_needs_approval(db, org["saket"], org["shivam"].id,
                                values["ownership"]) is True


def test_repeat_in_30d_needs_approval(db, org):
    values = seed_values(db)
    # first standard award from manager auto-issues
    assert award_needs_approval(db, org["siddhant"], org["shivam"].id,
                                values["ownership"]) is False
    create_award(db, org["siddhant"], org["shivam"].id, values["ownership"],
                 note="great work")
    # a repeat of the same awarder→recipient→value within 30 days needs approval
    assert award_needs_approval(db, org["siddhant"], org["shivam"].id,
                                values["ownership"]) is True


def test_feedback_out_masks_anonymous_for_non_admin(db, org):
    f = models.Feedback(from_user_id=org["saket"].id, to_user_id=org["shivam"].id,
                        type="peer", body="nice job", anonymous=True)
    db.add(f); db.flush(); db.refresh(f)
    # shivam (recipient, not admin) sees the author masked
    out = feedback_out(f, org["shivam"])
    assert out["fromUserName"] == "Anonymous"
    assert out["fromUserId"] is None


def test_feedback_out_unmasks_for_admin(db, org):
    org["satish"].is_admin = True
    db.flush()
    f = models.Feedback(from_user_id=org["saket"].id, to_user_id=org["shivam"].id,
                        type="peer", body="nice job", anonymous=True)
    db.add(f); db.flush(); db.refresh(f)
    out = feedback_out(f, org["satish"])
    assert out["fromUserName"] == org["saket"].name
    assert out["fromUserId"] == str(org["saket"].id)
