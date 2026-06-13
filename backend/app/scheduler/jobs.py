from app.core.config import get_settings
from app.db.base import SessionLocal
from sqlalchemy import select


def sync_all_connected() -> None:
    """Periodic: sync every user with a connected Microsoft integration."""
    if not get_settings().microsoft_enabled:
        return
    from app.db.models import Integration, User
    from app.services.sync import sync_user
    db = SessionLocal()
    try:
        users = db.execute(
            select(User).join(Integration, Integration.user_id == User.id)
            .where(Integration.provider == "microsoft", Integration.status == "connected")
        ).scalars().all()
        for u in users:
            try:
                sync_user(db, u)
            except Exception:
                db.rollback()
    finally:
        db.close()


def _active_users(db):
    from app.db.models import User
    return db.execute(select(User).where(User.active.is_(True))).scalars().all()


def _active_managers(db):
    """Active users who manage at least one other active user."""
    from app.db.models import User
    rows = db.execute(
        select(User.manager_id).where(User.active.is_(True),
                                      User.manager_id.is_not(None)).distinct()
    ).scalars().all()
    if not rows:
        return []
    return db.execute(
        select(User).where(User.id.in_(rows), User.active.is_(True))
    ).scalars().all()


def nightly_utilization() -> None:
    """02:00 — recompute derived utilization signals for every active user."""
    from app.services.dates import today_key
    from app.services.util_svc import compute_utilization_for_user
    db = SessionLocal()
    try:
        day = today_key()
        for u in _active_users(db):
            try:
                compute_utilization_for_user(db, u, day)
                db.commit()
            except Exception:
                db.rollback()
    finally:
        db.close()


def _push_brief(recipient, brief) -> None:
    """Best-effort email delivery of a generated brief. No-op unless SMTP is
    configured and the recipient has an email — errors are swallowed so a flaky
    mail server can never break the scheduled run."""
    from app.services import notify
    if not (notify.status()["email"] and recipient.email):
        return
    try:
        notify.send_email(recipient.email, "Your Pulse brief", brief.content_md)
    except Exception:
        pass


def morning_briefs() -> None:
    """08:00 — generate each active user's morning brief."""
    from app.services.dates import today_key
    from app.services.brief_svc import generate_brief
    db = SessionLocal()
    try:
        day = today_key()
        for u in _active_users(db):
            try:
                brief = generate_brief(db, u, day, "morning")
                db.commit()
                _push_brief(u, brief)
            except Exception:
                db.rollback()
    finally:
        db.close()


def evening_briefs() -> None:
    """18:00 — generate each active user's evening brief."""
    from app.services.dates import today_key
    from app.services.brief_svc import generate_brief
    db = SessionLocal()
    try:
        day = today_key()
        for u in _active_users(db):
            try:
                brief = generate_brief(db, u, day, "evening")
                db.commit()
                _push_brief(u, brief)
            except Exception:
                db.rollback()
    finally:
        db.close()


def pre_one_on_one_rollups() -> None:
    """17:30 — generate a draft evening rollup for every active manager."""
    from app.services.dates import today_key
    from app.services.rollup_svc import generate_rollup
    db = SessionLocal()
    try:
        day = today_key()
        for m in _active_managers(db):
            try:
                generate_rollup(db, m, day, kind="evening")
                db.commit()
            except Exception:
                db.rollback()
    finally:
        db.close()
