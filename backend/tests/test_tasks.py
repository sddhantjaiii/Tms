from tests.conftest import login


def mk_task(client, **kw):
    body = {"title": "Test task", "month": "2026-06-01"} | kw
    return client.post("/api/tasks", json=body)


def test_create_update_delete_own_task(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    r = client.patch(f"/api/tasks/{t['id']}", json={"status": "Done"})
    assert r.json()["percentComplete"] == 100  # Done forces 100
    assert client.delete(f"/api/tasks/{t['id']}").status_code == 200


def test_manager_comment_is_manager_only(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    res = client.patch(f"/api/tasks/{t['id']}/comment", json={"managerComments": "x"})
    assert res.status_code == 403
    login(client, "siddhant")
    res = client.patch(f"/api/tasks/{t['id']}/comment", json={"managerComments": "good"})
    assert res.status_code == 200


def test_report_cannot_touch_managers_task(client, org):
    login(client, "siddhant")
    t = mk_task(client).json()
    login(client, "saket")
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "Done"}).status_code == 403
    assert client.get("/api/tasks?month=2026-06-01").json() == []  # not even visible


def test_create_for_report(client, org):
    login(client, "siddhant")
    assert mk_task(client, userId=str(org["saket"].id)).status_code == 200


def test_userid_filter_outside_subtree_403(client, org):
    login(client, "saket")
    res = client.get(f"/api/tasks?month=2026-06-01&userId={org['siddhant'].id}")
    assert res.status_code == 403


def test_percent_clamped_and_partial_patch(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    r = client.patch(f"/api/tasks/{t['id']}", json={"percentComplete": 150,
                                                    "weeklyUpdate": "wk"}).json()
    assert r["percentComplete"] == 100 and r["weeklyUpdate"] == "wk"
    assert r["title"] == "Test task"  # untouched fields stay
