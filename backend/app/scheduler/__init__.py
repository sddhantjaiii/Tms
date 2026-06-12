from apscheduler.schedulers.background import BackgroundScheduler
from app.core.config import get_settings
from app.scheduler.jobs import sync_all_connected

_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    if _scheduler or not get_settings().microsoft_enabled:
        return  # no-op when Microsoft isn't configured (incl. tests)
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(sync_all_connected, "interval", minutes=30, id="ms-sync")
    _scheduler.start()
