from tests.conftest import login, seed_values


def give(client, to_id, value_id, **kw):
    return client.post("/api/awards", json={"toUserId": to_id, "valueId": value_id, **kw})


def test_manager_award_standard_is_issued(client, org, db):
    vals = seed_values(db)
    login(client, "siddhant")  # siddhant manages shivam
    r = give(client, str(org["shivam"].id), str(vals["customer_first"].id),
             note="great work")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "issued"
    assert body["issuedAt"] is not None
    assert body["toUserName"] == "Shivam"
    assert body["valueKey"] == "customer_first"


def test_peer_award_is_pending_and_shows_in_recipient_managers_queue(client, org, db):
    vals = seed_values(db)
    # saket and shivam are peers (both report to siddhant); saket can't auto-issue
    login(client, "saket")
    r = give(client, str(org["shivam"].id), str(vals["velocity"].id), note="nice")
    assert r.status_code == 200, r.text
    award_id = r.json()["id"]
    assert r.json()["status"] == "pending"
    assert r.json()["issuedAt"] is None
    # the recipient's manager (siddhant) sees it in the pending queue
    login(client, "siddhant")
    pending = client.get("/api/awards/pending").json()
    assert [a["id"] for a in pending] == [award_id]
    # a non-manager sees nothing pending for others
    login(client, "saket")
    assert client.get("/api/awards/pending").json() == []


def test_manager_decision_issues_the_award(client, org, db):
    vals = seed_values(db)
    login(client, "saket")
    award_id = give(client, str(org["shivam"].id), str(vals["velocity"].id)).json()["id"]
    login(client, "siddhant")
    assert client.post(f"/api/awards/{award_id}/decision", json={"approve": True}).status_code == 200
    # now visible publicly + issued
    awards = client.get(f"/api/awards?toUserId={org['shivam'].id}").json()
    issued = [a for a in awards if a["id"] == award_id][0]
    assert issued["status"] == "issued"
    assert issued["issuedAt"] is not None


def test_non_manager_cannot_decide(client, org, db):
    vals = seed_values(db)
    login(client, "saket")
    award_id = give(client, str(org["shivam"].id), str(vals["velocity"].id)).json()["id"]
    login(client, "paras")  # peer, not shivam's manager
    assert client.post(f"/api/awards/{award_id}/decision", json={"approve": True}).status_code == 403


def test_leaderboard_counts_only_issued_public(client, org, db):
    vals = seed_values(db)
    # issued public (manager → report, standard)
    login(client, "siddhant")
    give(client, str(org["shivam"].id), str(vals["customer_first"].id))
    # issued but PRIVATE — excluded from leaderboard
    give(client, str(org["shivam"].id), str(vals["ownership"].id), visibility="private")
    # pending (peer award) — excluded
    login(client, "saket")
    give(client, str(org["shivam"].id), str(vals["velocity"].id))
    login(client, "siddhant")
    board = client.get("/api/leaderboard?scope=org").json()
    row = [r for r in board if r["userId"] == str(org["shivam"].id)][0]
    assert row["count"] == 1
    assert row["byValue"] == {"customer_first": 1}


def test_cannot_award_yourself(client, org, db):
    vals = seed_values(db)
    login(client, "siddhant")
    r = give(client, str(org["siddhant"].id), str(vals["customer_first"].id))
    assert r.status_code == 400


def test_leadership_tier_always_pending_even_for_manager(client, org, db):
    vals = seed_values(db)
    login(client, "siddhant")  # manages shivam, but be_bold is leadership tier
    r = give(client, str(org["shivam"].id), str(vals["be_bold"].id))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending"


def test_repeat_same_award_within_30d_is_pending(client, org, db):
    vals = seed_values(db)
    login(client, "siddhant")
    first = give(client, str(org["shivam"].id), str(vals["customer_first"].id))
    assert first.json()["status"] == "issued"
    second = give(client, str(org["shivam"].id), str(vals["customer_first"].id))
    assert second.json()["status"] == "pending"


def test_award_cannot_be_decided_twice(client, org, db):
    from tests.conftest import seed_values
    vals = seed_values(db)
    login(client, "siddhant")
    # peer award (saket->shivam, not managed) lands pending, routed to shivam's manager (siddhant)
    login(client, "saket")
    a = client.post("/api/awards", json={"toUserId": str(org["shivam"].id),
                                         "valueId": str(vals["velocity"].id),
                                         "note": "nice work"}).json()
    login(client, "siddhant")  # shivam's manager
    assert client.post(f"/api/awards/{a['id']}/decision", json={"approve": True}).status_code == 200
    # a second decision must not flip it
    assert client.post(f"/api/awards/{a['id']}/decision", json={"approve": False}).status_code == 409
