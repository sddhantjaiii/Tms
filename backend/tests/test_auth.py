from tests.conftest import login

def test_login_sets_cookie_and_me_works(client, org):
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "pw-saket"})
    assert res.status_code == 200
    assert "pulse_session" in res.cookies
    me = client.get("/api/me").json()
    assert me["user"]["name"] == "Saket"
    assert me["isManager"] is False

def test_bad_password_401(client, org):
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "nope"})
    assert res.status_code == 401

def test_inactive_user_rejected(client, org, db):
    org["saket"].active = False
    db.flush()
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "pw-saket"})
    assert res.status_code == 401

def test_me_requires_auth(client, org):
    assert client.get("/api/me").status_code == 401

def test_change_own_password(client, org):
    login(client, "saket")
    res = client.post("/api/me/password",
                      json={"currentPassword": "pw-saket", "newPassword": "longenough1"})
    assert res.status_code == 200
    client.post("/api/auth/logout")
    ok = client.post("/api/auth/login",
                     json={"email": "saket@klypup.com", "password": "longenough1"})
    assert ok.status_code == 200

def test_change_password_wrong_current_400(client, org):
    login(client, "saket")
    res = client.post("/api/me/password",
                      json={"currentPassword": "wrong", "newPassword": "longenough1"})
    assert res.status_code == 400

def test_short_new_password_400(client, org):
    login(client, "saket")
    res = client.post("/api/me/password",
                      json={"currentPassword": "pw-saket", "newPassword": "short"})
    assert res.status_code == 400


def test_me_with_tampered_token_401(client, org):
    login(client, "saket")
    client.cookies.set("pulse_session", "garbage-token")
    assert client.get("/api/me").status_code == 401


def test_logout_clears_session(client, org):
    login(client, "saket")
    client.post("/api/auth/logout")
    assert client.get("/api/me").status_code == 401
