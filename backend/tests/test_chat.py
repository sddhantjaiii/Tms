import pytest
from tests.conftest import login

@pytest.fixture
def fake_copilot(monkeypatch):
    def fake_run(db, user, message, history):
        return {"reply": f"You said: {message}. History had {len(history)} msgs.",
                "toolCalls": [{"tool": "team_snapshot", "summary": "Looked up team status"}]}
    monkeypatch.setattr("app.api.chat.run_copilot", fake_run)

def test_chat_creates_session_and_persists(client, org, fake_copilot):
    login(client, "siddhant")
    res = client.post("/api/chat", json={"message": "hello"}).json()
    assert "sessionId" in res
    assert res["reply"].startswith("You said: hello")
    assert res["toolCalls"][0]["tool"] == "team_snapshot"
    # replay
    msgs = client.get(f"/api/chat/sessions/{res['sessionId']}").json()
    roles = [m["role"] for m in msgs]
    assert roles == ["user", "assistant"]

def test_chat_threads_history(client, org, fake_copilot):
    login(client, "siddhant")
    sid = client.post("/api/chat", json={"message": "first"}).json()["sessionId"]
    res = client.post("/api/chat", json={"message": "second", "sessionId": sid}).json()
    assert "History had 2 msgs" in res["reply"]  # the prior user+assistant pair

def test_chat_session_is_owner_private(client, org, fake_copilot):
    login(client, "siddhant")
    sid = client.post("/api/chat", json={"message": "secret"}).json()["sessionId"]
    login(client, "saket")
    assert client.get(f"/api/chat/sessions/{sid}").status_code == 404
