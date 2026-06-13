"""Notification delivery — email (SMTP) + Teams/Slack webhooks.

Every function is an env-gated no-op: nothing leaves the box until the relevant
settings are configured (see app.core.config.Settings notify_* fields). Errors
are always swallowed so a flaky SMTP server or webhook can never break a request
or a scheduled job — callers treat delivery as best-effort.
"""
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import get_settings


def send_email(to: str, subject: str, body: str) -> bool:
    """Send a plain-text email. No-op (returns False) when SMTP isn't configured
    or `to` is empty; swallows all errors -> False."""
    s = get_settings()
    if not (s.SMTP_HOST and s.SMTP_FROM and to):
        return False
    try:
        msg = EmailMessage()
        msg["From"] = s.SMTP_FROM
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT) as server:
            server.starttls()
            if s.SMTP_USER:
                server.login(s.SMTP_USER, s.SMTP_PASSWORD)
            server.sendmail(s.SMTP_FROM, [to], msg.as_string())
        return True
    except Exception:
        return False


def post_webhook(url: str, text: str) -> bool:
    """POST `{"text": text}` to a Slack/Teams incoming webhook (both accept this
    shape). No-op when `url` is empty; swallows all errors -> False."""
    if not url:
        return False
    try:
        httpx.post(url, json={"text": text}, timeout=10)
        return True
    except Exception:
        return False


def post_recognition(award_summary: str) -> None:
    """Best-effort: post a recognition message to whichever of Teams/Slack is
    configured. Returns nothing — purely fire-and-forget."""
    s = get_settings()
    post_webhook(s.TEAMS_WEBHOOK_URL, award_summary)
    post_webhook(s.SLACK_WEBHOOK_URL, award_summary)


def status() -> dict:
    """Per-channel configured flags (booleans only — never secrets)."""
    return get_settings().notify_status
