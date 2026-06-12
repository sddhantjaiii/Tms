from tests.conftest import login

def put(client, **kw):
    body = {"date": "2026-06-12", "kind": "morning", "yesterday": "y",
            "today": "t", "blockers": None} | kw
    return client.put("/api/standups", json=body)

def test_self_upsert_and_update(client, org):
    login(client, "saket")
    assert put(client).status_code == 200
    assert put(client, today="changed").status_code == 200  # conflict-update
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert len(rows) == 1 and rows[0]["today"] == "changed"

def test_manager_can_post_for_report(client, org):
    login(client, "siddhant")
    assert put(client, userId=str(org["saket"].id)).status_code == 200

def test_report_cannot_post_for_manager(client, org):
    login(client, "saket")
    assert put(client, userId=str(org["siddhant"].id)).status_code == 403

def test_list_is_scoped(client, org):
    login(client, "siddhant"); put(client)
    login(client, "saket")
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert all(r["userName"] == "Saket" for r in rows)

def test_evening_kind_and_empty_strings_cleaned(client, org):
    login(client, "saket")
    put(client, kind="evening", yesterday="  ", today="plan tomorrow")
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    ev = next(r for r in rows if r["kind"] == "evening")
    assert ev["yesterday"] is None and ev["today"] == "plan tomorrow"
