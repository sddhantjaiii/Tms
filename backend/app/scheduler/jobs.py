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
