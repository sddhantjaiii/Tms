from tests.conftest import login


def test_submit_top_down(client, org):
    login(client, "siddhant")  # manages shivam
    r = client.post("/api/feedback", json={"toUserId": str(org["shivam"].id),
                                           "type": "top_down", "ratings": {"velocity": 5},
                                           "body": "strong sprint"})
    assert r.status_code == 200, r.text
    f = r.json()
    assert f["type"] == "top_down" and f["toUserName"] == "Shivam"
    assert f["fromUserName"] == "Siddhant" and f["fromUserId"] == str(org["siddhant"].id)


def test_submit_upward(client, org):
    login(client, "shivam")
    r = client.post("/api/feedback", json={"toUserId": str(org["siddhant"].id),
                                           "type": "upward", "body": "clear direction"})
    assert r.status_code == 200, r.text
    assert r.json()["type"] == "upward"


def test_anonymous_peer_masks_author_from_recipient(client, org):
    # shivam gives anonymous peer feedback to saket (both report to siddhant)
    login(client, "shivam")
    r = client.post("/api/feedback", json={"toUserId": str(org["saket"].id),
                                           "type": "peer", "body": "great collaborator",
                                           "anonymous": True})
    assert r.status_code == 200, r.text
    # recipient reads it: author masked
    login(client, "saket")
    received = client.get("/api/feedback?box=received").json()
    mine = [f for f in received if f["body"] == "great collaborator"]
    assert len(mine) == 1
    assert mine[0]["anonymous"] is True
    assert mine[0]["fromUserName"] == "Anonymous"
    assert mine[0]["fromUserId"] is None


def test_admin_can_unmask_anonymous_author(client, org, db):
    login(client, "shivam")
    fid = client.post("/api/feedback", json={"toUserId": str(org["saket"].id),
                                             "type": "peer", "body": "anon note",
                                             "anonymous": True}).json()["id"]
    # promote satish to admin for the unmask path
    org["satish"].is_admin = True
    db.flush()
    login(client, "satish")
    r = client.get(f"/api/feedback/{fid}/author")
    assert r.status_code == 200, r.text
    assert r.json() == {"fromUserId": str(org["shivam"].id), "fromUserName": "Shivam"}


def test_non_admin_cannot_unmask(client, org):
    login(client, "shivam")
    fid = client.post("/api/feedback", json={"toUserId": str(org["saket"].id),
                                             "type": "peer", "body": "anon note",
                                             "anonymous": True}).json()["id"]
    login(client, "saket")  # recipient, but not admin
    assert client.get(f"/api/feedback/{fid}/author").status_code == 403


def test_manager_sees_received_for_reports(client, org):
    login(client, "shivam")
    client.post("/api/feedback", json={"toUserId": str(org["saket"].id),
                                       "type": "peer", "body": "for saket"})
    login(client, "siddhant")  # manages saket
    received = client.get("/api/feedback?box=received").json()
    assert any(f["body"] == "for saket" for f in received)


def test_cannot_feedback_yourself(client, org):
    login(client, "siddhant")
    r = client.post("/api/feedback", json={"toUserId": str(org["siddhant"].id),
                                           "type": "kudos", "body": "nice"})
    assert r.status_code == 400


def test_unknown_feedback_type_rejected(client, org):
    login(client, "siddhant")
    r = client.post("/api/feedback", json={"toUserId": str(org["shivam"].id),
                                           "type": "bogus", "body": "x"})
    assert r.status_code == 400


def test_request_create_list_submit(client, org):
    # siddhant requests upward feedback from shivam
    login(client, "siddhant")
    rid = client.post("/api/feedback/requests", json={"targetId": str(org["shivam"].id),
                                                      "kind": "upward",
                                                      "cycleLabel": "Q2 2026"}).json()["id"]
    outgoing = client.get("/api/feedback/requests?box=outgoing").json()
    assert any(r["id"] == rid for r in outgoing)
    # target sees it incoming, then submits
    login(client, "shivam")
    incoming = client.get("/api/feedback/requests?box=incoming").json()
    assert any(r["id"] == rid and r["status"] == "pending" for r in incoming)
    r = client.patch(f"/api/feedback/requests/{rid}", json={"status": "submitted"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "submitted"


def test_only_target_can_submit_request(client, org):
    login(client, "siddhant")
    rid = client.post("/api/feedback/requests", json={"targetId": str(org["shivam"].id),
                                                      "kind": "upward",
                                                      "cycleLabel": "Q2 2026"}).json()["id"]
    # requester (not the target) cannot mark submitted
    assert client.patch(f"/api/feedback/requests/{rid}",
                        json={"status": "submitted"}).status_code == 403


def test_third_party_cannot_touch_request(client, org, db):
    login(client, "siddhant")
    rid = client.post("/api/feedback/requests", json={
        "targetId": str(org["shivam"].id), "kind": "upward",
        "cycleLabel": "Q2"}).json()["id"]
    # saket is neither requester nor target → must not flip it
    login(client, "saket")
    assert client.patch(f"/api/feedback/requests/{rid}", json={"status": "submitted"}).status_code == 403
    assert client.patch(f"/api/feedback/requests/{rid}", json={"status": "cancelled"}).status_code == 403
    assert client.patch(f"/api/feedback/requests/{rid}", json={"status": "bogus"}).status_code in (400, 403)
