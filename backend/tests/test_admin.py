from tests.conftest import login

def as_admin(client, org, db):
    org["siddhant"].is_admin = True
    db.flush()
    return login(client, "siddhant")

def test_non_admin_403(client, org):
    login(client, "siddhant")
    assert client.post("/api/admin/users",
                       json={"name": "X", "email": "x@k.com"}).status_code == 403

def test_create_and_update_user(client, org, db):
    as_admin(client, org, db)
    u = client.post("/api/admin/users",
                    json={"name": "Hari Om", "email": "hari@klypup.com",
                          "password": "longenough1"}).json()
    res = client.patch(f"/api/admin/users/{u['id']}", json={"roleTitle": "Sr. DevOps"})
    assert res.json()["ok"] is True
    detail = client.get(f"/api/users/{u['id']}").json()
    assert detail["roleTitle"] == "Sr. DevOps"

def test_short_password_rejected(client, org, db):
    as_admin(client, org, db)
    res = client.post("/api/admin/users",
                      json={"name": "Y", "email": "y@k.com", "password": "short"})
    assert res.status_code == 400

def test_cycle_rejected(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['satish'].id}",
                       json={"managerId": str(org['saket'].id)})
    assert res.status_code == 400  # satish<-...<-saket would loop

def test_cannot_self_demote(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['siddhant'].id}", json={"isAdmin": False})
    assert res.status_code == 400
    res = client.patch(f"/api/admin/users/{org['siddhant'].id}", json={"active": False})
    assert res.status_code == 400

def test_duplicate_email_409(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['saket'].id}",
                       json={"email": "shivam@klypup.com"})
    assert res.status_code == 409

def test_password_reset_flag(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['saket'].id}",
                       json={"newPassword": "freshpass123"})
    assert res.json()["passwordChanged"] is True
    client.post("/api/auth/logout")
    ok = client.post("/api/auth/login",
                     json={"email": "saket@klypup.com", "password": "freshpass123"})
    assert ok.status_code == 200

def test_projects_crud(client, org, db):
    as_admin(client, org, db)
    p = client.post("/api/admin/projects", json={"name": "New Proj"}).json()
    assert client.post("/api/admin/projects",
                       json={"name": "New Proj"}).status_code == 409
    assert client.delete(f"/api/admin/projects/{p['id']}").status_code == 200
