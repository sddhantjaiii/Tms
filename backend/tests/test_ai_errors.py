"""AI / AWS Bedrock error-handling tests.

Every AI feature calls AWS Bedrock via strands/botocore. When the SSO token
expires botocore raises LoginRefreshRequired (a subclass of BotoCoreError);
access/throttle issues raise ClientError. The FastAPI exception handlers in
app.main turn those into a clean 503 with an actionable message instead of an
opaque 500 traceback.

review-draft is the easiest endpoint to exercise: the router calls
app.api.review_draft.draft_review, which we monkeypatch to raise the relevant
botocore exception. Org setup (priti <- satish <- siddhant <- {shivam, ...})
comes from conftest; siddhant manages shivam so the call gets past the
can_manage authz gate and reaches the (patched) agent.
"""
from datetime import date

from botocore.exceptions import ClientError, LoginRefreshRequired

from tests.conftest import login

MONTH = date(2026, 6, 1)


def test_expired_sso_token_returns_503(client, org, db, monkeypatch):
    """An expired AWS SSO token (LoginRefreshRequired, a BotoCoreError) is
    caught by the BotoCoreError handler and surfaced as a 503, not a 500."""

    def boom(context_md: str):
        raise LoginRefreshRequired(error_msg="expired")

    monkeypatch.setattr("app.api.review_draft.draft_review", boom)

    login(client, "siddhant")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 503, r.text
    assert "unavailable" in r.json()["detail"].lower()


def test_access_denied_client_error_returns_503(client, org, db, monkeypatch):
    """A Bedrock ClientError with AccessDeniedException maps to a 503 with the
    credentials/permissions message."""

    def boom(context_md: str):
        raise ClientError(
            {"Error": {"Code": "AccessDeniedException", "Message": "no"}},
            "Converse",
        )

    monkeypatch.setattr("app.api.review_draft.draft_review", boom)

    login(client, "siddhant")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 503, r.text
    assert "denied" in r.json()["detail"].lower()


def test_throttling_client_error_returns_503(client, org, db, monkeypatch):
    """A throttling ClientError maps to a 503 with the rate-limited message."""

    def boom(context_md: str):
        raise ClientError(
            {"Error": {"Code": "ThrottlingException", "Message": "slow down"}},
            "Converse",
        )

    monkeypatch.setattr("app.api.review_draft.draft_review", boom)

    login(client, "siddhant")
    r = client.post(
        f"/api/reviews/draft?userId={org['shivam'].id}&month={MONTH.isoformat()}")
    assert r.status_code == 503, r.text
    assert "rate limited" in r.json()["detail"].lower()
