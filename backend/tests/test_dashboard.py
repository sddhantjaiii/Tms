from tests.conftest import login


def test_dashboard_shape_and_scoping(client, org):
    login(client, "saket")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    assert set(d) >= {"stats", "reviews", "trend", "blockers", "standupsToday", "recentAudit"}
    assert d["stats"]["activeMembers"] == 1   # saket only sees himself
    assert len(d["trend"]) == 6


def test_dashboard_aggregates(client, org, db):
    from datetime import date
    from app.db.models import MonthlyReview, Task
    db.add_all([
        MonthlyReview(user_id=org["saket"].id, month=date(2026, 6, 1),
                      tasks_planned=10, tasks_completed=8, perf_score=4.0,
                      status="Delayed", remarks="r"),
        MonthlyReview(user_id=org["shivam"].id, month=date(2026, 6, 1),
                      tasks_planned=10, tasks_completed=10, perf_score=5.0),
        Task(user_id=org["saket"].id, month=date(2026, 6, 1), title="Blocked one",
             status="Blocked", blockers="waiting"),
    ])
    db.flush()
    login(client, "siddhant")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    assert d["stats"]["planned"] == 20 and d["stats"]["completed"] == 18
    assert d["stats"]["avgScore"] == 4.5
    assert d["stats"]["completionRate"] == 90
    assert any(b["title"] == "Blocked one" for b in d["blockers"])
    assert any(r["status"] == "Delayed" for r in d["reviews"])


def test_audit_requires_manager(client, org):
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403
    login(client, "siddhant")
    assert client.get("/api/audit").status_code == 200
