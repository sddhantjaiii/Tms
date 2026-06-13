"""Notification status + test endpoints.

`GET /api/notify/status` returns per-channel configured booleans (never secrets)
for any signed-in user. `POST /api/notify/test` (admin only) fires a real test
email to the admin and a test post to the Teams + Slack webhooks, reporting which
channels were attempted/configured — every send is an env-gated no-op, so nothing
leaves the box until SMTP/webhooks are configured.
"""
from fastapi import APIRouter, Depends

from app.core.deps import require_admin
from app.db.models import User
from app.services import notify

router = APIRouter(prefix="/api", tags=["notify"])


@router.get("/notify/status")
def notify_status() -> dict:
    return notify.status()


@router.post("/notify/test")
def notify_test(me: User = Depends(require_admin)) -> dict:
    s = notify.status()
    email = bool(s["email"] and me.email) and notify.send_email(
        me.email, "Pulse test notification",
        "This is a test notification from Pulse.",
    )
    text = "Pulse test notification \U0001F514"
    from app.core.config import get_settings
    settings = get_settings()
    teams = bool(s["teams"]) and notify.post_webhook(settings.TEAMS_WEBHOOK_URL, text)
    slack = bool(s["slack"]) and notify.post_webhook(settings.SLACK_WEBHOOK_URL, text)
    return {"email": bool(email), "teams": bool(teams), "slack": bool(slack)}
