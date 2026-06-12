from tests.conftest import login

def test_integrations_list_empty(client, org):
    login(client, "saket")
    assert client.get("/api/integrations").json() == []

def test_connect_disabled_when_not_configured(client, org):
    login(client, "siddhant")
    res = client.get("/api/integrations/microsoft/connect", follow_redirects=False)
    # not configured → 400 with a clear message (no env vars in tests)
    assert res.status_code == 400
    assert "not configured" in res.json()["detail"].lower()

def test_integration_row_hides_tokens(client, org, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("secret-token"),
                       refresh_token_enc=encrypt("refresh"), status="connected"))
    db.flush()
    login(client, "siddhant")
    rows = client.get("/api/integrations").json()
    assert rows and rows[0]["provider"] == "microsoft" and rows[0]["status"] == "connected"
    blob = str(rows)
    assert "secret-token" not in blob and "access_token_enc" not in blob

def test_disconnect(client, org, db):
    from app.db.models import Integration
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft", status="connected"))
    db.flush()
    login(client, "siddhant")
    assert client.delete("/api/integrations/microsoft").status_code == 200
    assert client.get("/api/integrations").json() == []


def test_callback_requires_auth(client, org):
    # no session → callback must not write tokens
    client.cookies.clear()
    res = client.get("/api/integrations/microsoft/callback?code=x&state=y",
                     follow_redirects=False)
    assert res.status_code == 401


def test_callback_rejects_forged_state(client, org, monkeypatch):
    # authenticated + Microsoft fully "enabled", but no/mismatched nonce cookie →
    # the per-request state check must reject before any token exchange
    from app.api.integrations import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_MICROSOFT_ENTRA_ID_ID", "id", raising=False)
    monkeypatch.setattr(s, "AUTH_MICROSOFT_ENTRA_ID_SECRET", "secret", raising=False)
    monkeypatch.setattr(s, "AUTH_MICROSOFT_ENTRA_ID_ISSUER",
                        "https://login.microsoftonline.com/t/v2.0", raising=False)
    login(client, "siddhant")
    res = client.get("/api/integrations/microsoft/callback?code=x&state=forged",
                     follow_redirects=False)
    assert res.status_code == 400
    assert "state" in res.json()["detail"].lower()
