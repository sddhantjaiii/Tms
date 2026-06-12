from tests.conftest import login

def test_add_and_list_own_talking_points(client, org):
    login(client, "siddhant")
    r = client.post("/api/talking-points",
                    json={"withUserId": str(org["satish"].id), "body": "raise headcount"})
    assert r.status_code == 200
    tps = client.get(f"/api/talking-points?withUserId={org['satish'].id}").json()
    assert len(tps) == 1 and tps[0]["body"] == "raise headcount" and tps[0]["resolved"] is False

def test_talking_points_are_owner_private(client, org):
    login(client, "siddhant")
    client.post("/api/talking-points",
                json={"withUserId": str(org["satish"].id), "body": "secret agenda"})
    # the OTHER party (satish) does not see siddhant's agenda items about their 1:1
    login(client, "satish")
    assert client.get(f"/api/talking-points?withUserId={org['siddhant'].id}").json() == []

def test_resolve_talking_point(client, org):
    login(client, "siddhant")
    tid = client.post("/api/talking-points",
                      json={"withUserId": str(org["saket"].id), "body": "x"}).json()["id"]
    assert client.patch(f"/api/talking-points/{tid}", json={"resolved": True}).status_code == 200
    open_only = client.get(f"/api/talking-points?withUserId={org['saket'].id}&resolved=false").json()
    assert open_only == []

def test_cannot_resolve_others_talking_point(client, org):
    login(client, "siddhant")
    tid = client.post("/api/talking-points",
                      json={"withUserId": str(org["saket"].id), "body": "x"}).json()["id"]
    login(client, "satish")
    assert client.patch(f"/api/talking-points/{tid}", json={"resolved": True}).status_code == 403
