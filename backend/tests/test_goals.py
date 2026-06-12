from tests.conftest import login


def mk_goal(client, **kw):
    body = {"title": "Ship Phase 6A"} | kw
    return client.post("/api/goals", json=body)


def test_create_list_patch_own_goal(client, org):
    login(client, "saket")
    g = mk_goal(client, description="OKR", targetDate="2026-09-30").json()
    assert g["ownerId"] == str(org["saket"].id)
    assert g["ownerName"] == org["saket"].name
    assert g["status"] == "active" and g["latestProgress"] is None

    rows = client.get("/api/goals").json()
    assert [r["id"] for r in rows] == [g["id"]]

    r = client.patch(f"/api/goals/{g['id']}",
                     json={"title": "Renamed", "status": "done"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert client.get("/api/goals").json()[0]["title"] == "Renamed"
    assert client.get("/api/goals").json()[0]["status"] == "done"


def test_post_sets_owner_to_me_only(client, org):
    # POST takes no ownerId — the goal is always owned by the caller
    login(client, "siddhant")
    g = mk_goal(client).json()
    assert g["ownerId"] == str(org["siddhant"].id)


def test_manager_sees_report_goals_and_checks_in(client, org):
    login(client, "saket")
    g = mk_goal(client).json()

    # manager (siddhant) can view the report's goals via ownerId
    login(client, "siddhant")
    rows = client.get(f"/api/goals?ownerId={org['saket'].id}").json()
    assert [r["id"] for r in rows] == [g["id"]]

    # manager can check in on the report's goal
    r = client.post(f"/api/goals/{g['id']}/checkin",
                    json={"progressPct": 40, "note": "good progress"})
    assert r.status_code == 200
    c = r.json()
    assert c["goalId"] == g["id"] and c["progressPct"] == 40
    assert c["byUserId"] == str(org["siddhant"].id)


def test_checkin_updates_latest_progress(client, org):
    login(client, "saket")
    g = mk_goal(client).json()
    client.post(f"/api/goals/{g['id']}/checkin", json={"progressPct": 20})
    client.post(f"/api/goals/{g['id']}/checkin", json={"progressPct": 75})
    row = client.get("/api/goals").json()[0]
    assert row["latestProgress"] == 75  # most-recent checkin wins
    assert len(row["checkins"]) == 2


def test_peer_cannot_view_or_checkin(client, org):
    login(client, "saket")
    g = mk_goal(client).json()

    # shivam is a peer (same manager) — cannot view saket's goals
    login(client, "shivam")
    assert client.get(f"/api/goals?ownerId={org['saket'].id}").status_code == 403
    # and cannot check in on the peer's goal
    assert client.post(f"/api/goals/{g['id']}/checkin",
                       json={"progressPct": 10}).status_code == 403


def test_report_cannot_patch_managers_goal(client, org):
    login(client, "siddhant")
    g = mk_goal(client).json()
    login(client, "saket")
    assert client.patch(f"/api/goals/{g['id']}",
                        json={"title": "hijack"}).status_code == 403


def test_progress_clamped(client, org):
    login(client, "saket")
    g = mk_goal(client).json()
    c = client.post(f"/api/goals/{g['id']}/checkin",
                    json={"progressPct": 150}).json()
    assert c["progressPct"] == 100
