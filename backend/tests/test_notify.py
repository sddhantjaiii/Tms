"""Foundation tests for app.services.notify.

The notify settings default to "" (conftest leaves the env empty), so every
channel must be a safe no-op: status() reports all-false and send_email /
post_webhook return False without ever touching SMTP or the network.
"""
from app.services import notify


def test_status_all_false_when_unset():
    s = notify.status()
    assert s == {"email": False, "teams": False, "slack": False}


def test_send_email_noop_when_unset():
    # No SMTP_HOST/SMTP_FROM configured -> no-op, returns False (never connects).
    assert notify.send_email("someone@klypup.com", "Hi", "body") is False


def test_post_webhook_noop_when_url_empty():
    # Empty url -> no-op, returns False (never hits the network).
    assert notify.post_webhook("", "hello") is False


def test_post_recognition_noop_when_unset():
    # Best-effort + fire-and-forget: returns None and never raises when no
    # webhooks are configured.
    assert notify.post_recognition("Siddhant recognized Saket — Ownership") is None
