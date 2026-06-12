from tests.conftest import login, seed_values


def test_list_returns_seeded_values_ordered(client, org, db):
    seed_values(db)
    login(client, "saket")  # any signed-in user can list
    rows = client.get("/api/values").json()
    assert [v["key"] for v in rows] == [
        "customer_first", "velocity", "ownership", "people", "be_bold", "community"]
    assert rows[0]["colorClass"] == "bdg-blue" and rows[0]["sortOrder"] == 0
    assert rows[4]["tier"] == "leadership"


def test_list_active_filter(client, org, db):
    vals = seed_values(db)
    vals["velocity"].active = False
    db.flush()
    login(client, "saket")
    active = client.get("/api/values?active=true").json()
    assert "velocity" not in [v["key"] for v in active]
    inactive = client.get("/api/values?active=false").json()
    assert [v["key"] for v in inactive] == ["velocity"]


def test_admin_creates_value(client, org, db):
    org["siddhant"].is_admin = True
    db.flush()
    login(client, "siddhant")
    r = client.post("/api/values", json={
        "key": "innovation", "label": "Innovation", "icon": "ti-bulb",
        "colorClass": "bdg-amber", "tier": "standard", "sortOrder": 9, "active": True})
    assert r.status_code == 200, r.text
    keys = [v["key"] for v in client.get("/api/values").json()]
    assert "innovation" in keys


def test_admin_rejects_bad_tier(client, org, db):
    org["siddhant"].is_admin = True
    db.flush()
    login(client, "siddhant")
    r = client.post("/api/values", json={
        "key": "x", "label": "X", "icon": "ti-x", "colorClass": "bdg-blue",
        "tier": "platinum"})
    assert r.status_code == 400


def test_admin_edits_value(client, org, db):
    org["siddhant"].is_admin = True
    db.flush()
    vals = seed_values(db)
    login(client, "siddhant")
    vid = str(vals["velocity"].id)
    r = client.patch(f"/api/values/{vid}", json={"label": "Speed", "active": False})
    assert r.status_code == 200
    row = next(v for v in client.get("/api/values").json() if v["id"] == vid)
    assert row["label"] == "Speed" and row["active"] is False


def test_admin_deletes_value(client, org, db):
    org["siddhant"].is_admin = True
    db.flush()
    vals = seed_values(db)
    login(client, "siddhant")
    vid = str(vals["community"].id)
    assert client.delete(f"/api/values/{vid}").status_code == 200
    assert vid not in [v["id"] for v in client.get("/api/values").json()]


def test_non_admin_cannot_create(client, org, db):
    login(client, "siddhant")  # org makes siddhant non-admin
    assert client.post("/api/values", json={
        "key": "x", "label": "X", "icon": "ti-x", "colorClass": "bdg-blue",
        "tier": "standard"}).status_code == 403


def test_non_admin_cannot_edit_or_delete(client, org, db):
    vals = seed_values(db)
    vid = str(vals["people"].id)
    login(client, "shivam")
    assert client.patch(f"/api/values/{vid}", json={"label": "Folks"}).status_code == 403
    assert client.delete(f"/api/values/{vid}").status_code == 403
