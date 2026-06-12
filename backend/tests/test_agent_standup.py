from tests.conftest import login


def _create_key(client, label=None):
    body = {} if label is None else {"label": label}
    res = client.post("/api/agent-keys", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_create_key_returns_raw_once(client, org):
    login(client, "saket")
    out = _create_key(client, label="my bot")
    assert out["key"].startswith("pak_")
    assert "id" in out

    # GET never exposes the raw key or its hash
    rows = client.get("/api/agent-keys").json()
    assert len(rows) == 1
    k = rows[0]
    assert k["id"] == out["id"]
    assert k["label"] == "my bot"
    assert k["active"] is True
    assert "key" not in k and "keyHash" not in k and "key_hash" not in k


def test_raw_key_files_standup_as_user(client, org):
    login(client, "saket")
    raw = _create_key(client)["key"]

    res = client.post(
        "/api/agent/standup",
        headers={"X-Agent-Key": raw},
        json={"date": "2026-06-12", "kind": "morning",
              "yesterday": "shipped X", "today": "build Y", "blockers": None},
    )
    assert res.status_code == 200, res.text

    # the standup belongs to saket and is marked source='agent'
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert len(rows) == 1
    s = rows[0]
    assert s["userName"] == "Saket"
    assert s["source"] == "agent"
    assert s["today"] == "build Y"


def test_bad_key_401(client, org):
    res = client.post(
        "/api/agent/standup",
        headers={"X-Agent-Key": "pak_not-a-real-key"},
        json={"date": "2026-06-12", "kind": "morning", "today": "t"},
    )
    assert res.status_code == 401, res.text


def test_missing_key_401(client, org):
    res = client.post(
        "/api/agent/standup",
        json={"date": "2026-06-12", "kind": "morning", "today": "t"},
    )
    assert res.status_code == 401, res.text


def test_delete_revokes_key(client, org):
    login(client, "saket")
    created = _create_key(client)
    raw = created["key"]

    # delete revokes it
    res = client.delete(f"/api/agent-keys/{created['id']}")
    assert res.status_code == 200, res.text
    assert client.get("/api/agent-keys").json() == []

    # the revoked raw key no longer authenticates
    res = client.post(
        "/api/agent/standup",
        headers={"X-Agent-Key": raw},
        json={"date": "2026-06-12", "kind": "morning", "today": "t"},
    )
    assert res.status_code == 401, res.text


def test_cannot_delete_another_users_key(client, org):
    login(client, "saket")
    created = _create_key(client)

    login(client, "shivam")
    res = client.delete(f"/api/agent-keys/{created['id']}")
    assert res.status_code == 404, res.text
