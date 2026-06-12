from tests.conftest import login


def mk_task(client, **kw):
    body = {"title": "Hours task", "month": "2026-06-01"} | kw
    return client.post("/api/tasks", json=body)


def test_create_with_estimate(client, org):
    login(client, "saket")
    t = mk_task(client, estimateHours=8.5).json()
    assert t["estimateHours"] == 8.5
    assert t["actualHours"] is None
    assert t["hoursVariance"] is None  # only one side present


def test_patch_actual_computes_variance(client, org):
    login(client, "saket")
    t = mk_task(client, estimateHours=8.0).json()
    r = client.patch(f"/api/tasks/{t['id']}", json={"actualHours": 10.0}).json()
    assert r["estimateHours"] == 8.0
    assert r["actualHours"] == 10.0
    assert r["hoursVariance"] == 2.0  # actual - estimate


def test_create_with_both_negative_variance(client, org):
    login(client, "saket")
    t = mk_task(client, estimateHours=12.0, actualHours=9.0).json()
    assert t["estimateHours"] == 12.0
    assert t["actualHours"] == 9.0
    assert t["hoursVariance"] == -3.0


def test_task_out_fields_present_when_unset(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    # serializer always emits the three keys, even when nothing was set
    assert t["estimateHours"] is None
    assert t["actualHours"] is None
    assert t["hoursVariance"] is None


def test_partial_patch_leaves_hours_untouched(client, org):
    login(client, "saket")
    t = mk_task(client, estimateHours=4.0, actualHours=4.0).json()
    # exclude_unset: a patch that omits hours must not clear them
    r = client.patch(f"/api/tasks/{t['id']}", json={"weeklyUpdate": "wk"}).json()
    assert r["estimateHours"] == 4.0
    assert r["actualHours"] == 4.0
    assert r["hoursVariance"] == 0.0


def test_patch_can_clear_hours_explicitly(client, org):
    login(client, "saket")
    t = mk_task(client, estimateHours=5.0, actualHours=5.0).json()
    # explicit null IS in the payload (set), so it clears
    r = client.patch(f"/api/tasks/{t['id']}", json={"actualHours": None}).json()
    assert r["estimateHours"] == 5.0
    assert r["actualHours"] is None
    assert r["hoursVariance"] is None
