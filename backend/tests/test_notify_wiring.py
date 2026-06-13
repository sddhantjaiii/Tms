"""B2 notification wiring — recognition posting on issued+public awards, and the
notify status/test endpoints. We monkeypatch app.services.notify.{post_recognition,
send_email} to record calls instead of hitting any real webhook/SMTP."""
import app.services.notify as notify
from tests.conftest import login, seed_values


def give(client, to_id, value_id, **kw):
    return client.post("/api/awards",
                       json={"toUserId": to_id, "valueId": value_id, **kw})


def _record_recognition(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(notify, "post_recognition",
                        lambda summary: calls.append(summary))
    return calls


def test_issuing_public_award_posts_recognition(client, org, db, monkeypatch):
    calls = _record_recognition(monkeypatch)
    vals = seed_values(db)
    login(client, "siddhant")  # manages shivam → standard award auto-issues
    r = give(client, str(org["shivam"].id), str(vals["customer_first"].id),
             note="great work")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "issued"
    assert len(calls) == 1
    # mentions both names + the value label
    assert "Siddhant" in calls[0] and "Shivam" in calls[0]
    assert "Customer first" in calls[0]


def test_private_award_does_not_post(client, org, db, monkeypatch):
    calls = _record_recognition(monkeypatch)
    vals = seed_values(db)
    login(client, "siddhant")
    r = give(client, str(org["shivam"].id), str(vals["customer_first"].id),
             visibility="private")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "issued"
    assert calls == []


def test_pending_award_does_not_post_until_approved(client, org, db, monkeypatch):
    calls = _record_recognition(monkeypatch)
    vals = seed_values(db)
    # peer award (saket → shivam) lands pending → no post yet
    login(client, "saket")
    award_id = give(client, str(org["shivam"].id), str(vals["velocity"].id)).json()["id"]
    assert calls == []
    # the recipient's manager approves → recognition fires once, public
    login(client, "siddhant")
    assert client.post(f"/api/awards/{award_id}/decision",
                       json={"approve": True}).status_code == 200
    assert len(calls) == 1
    assert "Saket" in calls[0] and "Shivam" in calls[0]


def test_rejecting_award_does_not_post(client, org, db, monkeypatch):
    calls = _record_recognition(monkeypatch)
    vals = seed_values(db)
    login(client, "saket")
    award_id = give(client, str(org["shivam"].id), str(vals["velocity"].id)).json()["id"]
    login(client, "siddhant")
    assert client.post(f"/api/awards/{award_id}/decision",
                       json={"approve": False}).status_code == 200
    assert calls == []


def test_approving_private_award_does_not_post(client, org, db, monkeypatch):
    calls = _record_recognition(monkeypatch)
    vals = seed_values(db)
    login(client, "saket")
    award_id = give(client, str(org["shivam"].id), str(vals["velocity"].id),
                    visibility="private").json()["id"]
    login(client, "siddhant")
    assert client.post(f"/api/awards/{award_id}/decision",
                       json={"approve": True}).status_code == 200
    assert calls == []


def test_status_returns_booleans(client, org, db):
    login(client, "saket")  # any signed-in user
    r = client.get("/api/notify/status")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"email", "teams", "slack"}
    assert all(isinstance(v, bool) for v in body.values())
    # conftest leaves notify env empty → everything unconfigured
    assert body == {"email": False, "teams": False, "slack": False}


def test_notify_test_is_admin_only(client, org, db):
    login(client, "saket")  # not an admin
    assert client.post("/api/notify/test").status_code == 403


def test_notify_test_admin_returns_per_channel_bools(client, org, db, monkeypatch):
    # record any attempted sends; with empty config all are no-ops returning False
    sent: list[tuple] = []
    monkeypatch.setattr(notify, "send_email",
                        lambda to, subj, body: sent.append((to, subj)) or False)
    org["siddhant"].is_admin = True
    db.flush()
    login(client, "siddhant")
    r = client.post("/api/notify/test")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"email", "teams", "slack"}
    assert all(isinstance(v, bool) for v in body.values())
    # nothing configured → all channels report False
    assert body == {"email": False, "teams": False, "slack": False}
