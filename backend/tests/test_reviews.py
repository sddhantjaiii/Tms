from tests.conftest import login

def put_review(client, user_id, **kw):
    body = {"userId": user_id, "month": "2026-06-01", "status": "On Track",
            "allocationPct": 100, "tasksPlanned": 10, "tasksCompleted": 8,
            "perfScore": 4.5, "project": "AI", "coreTasks": "ML", "remarks": None} | kw
    return client.put("/api/reviews", json=body)

def test_manager_upserts_review(client, org):
    login(client, "siddhant")
    assert put_review(client, str(org["saket"].id)).status_code == 200
    assert put_review(client, str(org["saket"].id), tasksCompleted=9).status_code == 200
    rows = client.get("/api/reviews?month=2026-06-01").json()
    saket = next(r for r in rows if r["userName"] == "Saket")
    assert saket["tasksCompleted"] == 9 and saket["perfScore"] == 4.5

def test_member_cannot_upsert_own_review(client, org):
    login(client, "saket")
    assert put_review(client, str(org["saket"].id)).status_code == 403

def test_copy_previous_month(client, org):
    login(client, "siddhant")
    put_review(client, str(org["saket"].id), month="2026-05-01")
    res = client.post("/api/reviews/copy", json={"month": "2026-06-01"})
    assert res.status_code == 200
    rows = client.get("/api/reviews?month=2026-06-01").json()
    copied = next(r for r in rows if r["userName"] == "Saket")
    assert copied["tasksPlanned"] == 0 and copied["project"] == "AI"
    assert copied["status"] == "On Track" and copied["perfScore"] is None

def test_copy_requires_manager(client, org):
    login(client, "saket")
    assert client.post("/api/reviews/copy", json={"month": "2026-06-01"}).status_code == 403

def test_export_is_xlsx(client, org):
    login(client, "siddhant")
    res = client.get("/api/reviews/export?month=2026-06-01")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml")
    assert "Pulse_Tracker_2026-06" in res.headers["content-disposition"]

def test_perf_score_clamped(client, org):
    login(client, "siddhant")
    put_review(client, str(org["saket"].id), perfScore=9.0)
    rows = client.get("/api/reviews?month=2026-06-01").json()
    assert rows[0]["perfScore"] == 5.0


def test_list_reviews_without_month_returns_history(client, org, db):
    login(client, "siddhant")
    put_review(client, str(org["saket"].id), month="2026-05-01")
    put_review(client, str(org["saket"].id), month="2026-06-01")
    # the member page calls /api/reviews?userId= with NO month → full history
    rows = client.get(f"/api/reviews?userId={org['saket'].id}").json()
    assert len(rows) == 2
    assert rows[0]["month"] >= rows[1]["month"]  # desc order
