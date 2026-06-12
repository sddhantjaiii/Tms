from datetime import date, datetime

from app.db import models
from app.services.insights import brief_out, rollup_out, utilization_out


def test_phase5_tables_exist():
    t = models.Base.metadata.tables
    assert {"briefs", "rollups", "utilization_signals"} <= set(t)


def test_brief_columns():
    c = {col.name for col in models.Base.metadata.tables["briefs"].columns}
    assert {"recipient_id", "brief_date", "kind", "content_md", "source_refs",
            "generated_at"} <= c


def test_rollup_columns():
    c = {col.name for col in models.Base.metadata.tables["rollups"].columns}
    assert {"manager_id", "roll_date", "kind", "summary_md", "source_standup_ids",
            "status", "approved_at", "created_at"} <= c


def test_utilization_signal_columns():
    c = {col.name for col in models.Base.metadata.tables["utilization_signals"].columns}
    assert {"user_id", "signal_date", "project_id", "project_name", "effort_pct",
            "rationale", "source_standup_id", "created_at"} <= c


def test_allocation_manual_columns_added():
    u = {col.name for col in models.Base.metadata.tables["users"].columns}
    m = {col.name for col in models.Base.metadata.tables["monthly_reviews"].columns}
    assert "allocation_manual" in u
    assert "allocation_manual" in m


def test_brief_out_shape(db, org):
    b = models.Brief(recipient_id=org["shivam"].id, brief_date=date(2026, 6, 13),
                     kind="morning", content_md="**Hi**",
                     source_refs=[{"entity": "task", "entityId": "x", "label": "T"}],
                     generated_at=datetime(2026, 6, 13, 8, 0, 0))
    db.add(b); db.flush(); db.refresh(b)
    out = brief_out(b)
    assert set(out.keys()) == {"id", "recipientId", "briefDate", "kind", "contentMd",
                               "sourceRefs", "generatedAt"}
    assert out["recipientId"] == str(org["shivam"].id)
    assert out["briefDate"] == "2026-06-13"
    assert out["kind"] == "morning"
    assert out["contentMd"] == "**Hi**"
    assert out["sourceRefs"] == [{"entity": "task", "entityId": "x", "label": "T"}]


def test_rollup_out_shape(db, org):
    r = models.Rollup(manager_id=org["siddhant"].id, roll_date=date(2026, 6, 13),
                      kind="evening", summary_md="# Team day",
                      source_standup_ids=["a", "b"], status="draft")
    db.add(r); db.flush(); db.refresh(r)
    out = rollup_out(r)
    assert set(out.keys()) == {"id", "managerId", "rollDate", "kind", "summaryMd",
                               "sourceStandupIds", "status", "approvedAt", "createdAt"}
    assert out["managerId"] == str(org["siddhant"].id)
    assert out["rollDate"] == "2026-06-13"
    assert out["summaryMd"] == "# Team day"
    assert out["sourceStandupIds"] == ["a", "b"]
    assert out["status"] == "draft"
    assert out["approvedAt"] is None


def test_utilization_out_shape(org):
    out = utilization_out(
        org["shivam"].id, date(2026, 6, 1), derived_pct=92, manual=True,
        manual_pct=100,
        by_project=[{"projectName": "Apollo", "effortPct": 60, "rationale": "billing"}],
        rationale="busy month",
    )
    assert {"userId", "month", "derivedPct", "manual", "manualPct", "byProject"} <= set(out.keys())
    assert out["userId"] == str(org["shivam"].id)
    assert out["month"] == "2026-06-01"
    assert out["derivedPct"] == 92
    assert out["manual"] is True
    assert out["manualPct"] == 100
    assert out["byProject"] == [{"projectName": "Apollo", "effortPct": 60, "rationale": "billing"}]


def test_seed_standups_for_util_helper(db, org):
    from tests.conftest import seed_standups_for_util
    rows = seed_standups_for_util(db, org)
    assert len(rows) >= 2
    user_ids = {r.user_id for r in rows}
    assert org["shivam"].id in user_ids
    assert org["saket"].id in user_ids
    assert all(r.kind == "morning" for r in rows)
