import pytest
from sqlalchemy import select
from tests.conftest import login, seed_standups_for_util
from app.agents.utilization import EffortItem
from app.db.models import UtilizationSignal
from app.services.util_svc import compute_utilization_for_user, derived_allocation

DAY = "2026-06-13"
MONTH = "2026-06-01"


@pytest.fixture
def fake_effort(monkeypatch):
    """Deterministic analyzer: a 70/30 split across two projects."""
    def fake(standup_text, project_names):
        return [
            EffortItem(projectName="Apollo", effortPct=70,
                       rationale="Most of the day on the Apollo export feature."),
            EffortItem(projectName="Helios", effortPct=30,
                       rationale="Some time on Helios reindexing."),
        ]
    monkeypatch.setattr("app.services.util_svc.analyze_effort", fake)


def test_recompute_writes_signals(client, db, org, fake_effort):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    res = client.post(f"/api/utilization/recompute?userId={org['shivam'].id}&date={DAY}")
    assert res.status_code == 200, res.text
    assert res.json() == {"signals": 2}
    rows = db.execute(select(UtilizationSignal).where(
        UtilizationSignal.user_id == org["shivam"].id)).scalars().all()
    assert {r.project_name for r in rows} == {"Apollo", "Helios"}
    assert all(r.signal_date.isoformat() == DAY for r in rows)


def test_recompute_is_idempotent(client, db, org, fake_effort):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    url = f"/api/utilization/recompute?userId={org['shivam'].id}&date={DAY}"
    client.post(url)
    client.post(url)
    rows = db.execute(select(UtilizationSignal).where(
        UtilizationSignal.user_id == org["shivam"].id)).scalars().all()
    assert len(rows) == 2  # replaced, not duplicated


def test_recompute_no_standup_writes_nothing(client, db, org, fake_effort):
    # paras has no standups seeded
    login(client, "siddhant")
    res = client.post(f"/api/utilization/recompute?userId={org['paras'].id}&date={DAY}")
    assert res.status_code == 200
    assert res.json() == {"signals": 0}


def test_derived_allocation_aggregates(client, db, org, fake_effort):
    seed_standups_for_util(db, org)
    compute_utilization_for_user(db, org["shivam"], __as_date(DAY))
    out = derived_allocation(db, org["shivam"].id, __as_date(MONTH))
    assert out["userId"] == str(org["shivam"].id)
    assert out["month"] == MONTH
    # day total = 70 + 30 = 100
    assert out["derivedPct"] == 100
    names = {p["projectName"]: p["effortPct"] for p in out["byProject"]}
    assert names == {"Apollo": 70, "Helios": 30}


def test_get_returns_derived(client, db, org, fake_effort):
    seed_standups_for_util(db, org)
    login(client, "siddhant")
    client.post(f"/api/utilization/recompute?userId={org['shivam'].id}&date={DAY}")
    res = client.get(f"/api/utilization?userId={org['shivam'].id}&month={MONTH}")
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["derivedPct"] == 100
    assert {p["projectName"] for p in out["byProject"]} == {"Apollo", "Helios"}


def test_get_self_allowed(client, db, org, fake_effort):
    seed_standups_for_util(db, org)
    login(client, "saket")
    res = client.get(f"/api/utilization?userId={org['saket'].id}&month={MONTH}")
    assert res.status_code == 200


def test_member_cannot_see_others_utilization(client, db, org, fake_effort):
    # saket is a leaf member; siddhant is his manager (above him) -> 403
    login(client, "saket")
    res = client.get(f"/api/utilization?userId={org['siddhant'].id}&month={MONTH}")
    assert res.status_code == 403
    # and a sibling
    res2 = client.get(f"/api/utilization?userId={org['shivam'].id}&month={MONTH}")
    assert res2.status_code == 403


def test_member_cannot_recompute(client, db, org, fake_effort):
    login(client, "saket")
    res = client.post(f"/api/utilization/recompute?userId={org['shivam'].id}&date={DAY}")
    assert res.status_code == 403


def test_member_cannot_recompute_self(client, db, org, fake_effort):
    # recompute is manager-only; self is not allowed (can_manage excludes self)
    login(client, "saket")
    res = client.post(f"/api/utilization/recompute?userId={org['saket'].id}&date={DAY}")
    assert res.status_code == 403


def test_manual_flag_surfaced(client, db, org, fake_effort):
    org["shivam"].allocation_manual = True
    org["shivam"].allocation_pct = 80
    db.flush()
    login(client, "siddhant")
    res = client.get(f"/api/utilization?userId={org['shivam'].id}&month={MONTH}")
    out = res.json()
    assert out["manual"] is True
    assert out["manualPct"] == 80


def test_manual_flag_false_when_derived_override(client, db, org, fake_effort):
    org["shivam"].allocation_manual = False
    db.flush()
    login(client, "siddhant")
    res = client.get(f"/api/utilization?userId={org['shivam'].id}&month={MONTH}")
    assert res.json()["manual"] is False


def test_empty_month_derived_none(client, db, org, fake_effort):
    login(client, "siddhant")
    res = client.get(f"/api/utilization?userId={org['paras'].id}&month={MONTH}")
    out = res.json()
    assert out["derivedPct"] is None
    assert out["byProject"] == []
    assert out["manualPct"] == 100


def __as_date(s):
    from datetime import date
    y, m, d = (int(x) for x in s.split("-"))
    return date(y, m, d)
