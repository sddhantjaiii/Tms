from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from app.core.config import get_settings
from app.scheduler.jobs import (
    evening_briefs,
    morning_briefs,
    nightly_utilization,
    pre_one_on_one_rollups,
    sync_all_connected,
)

_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    settings = get_settings()
    if not settings.SCHEDULER_ENABLED:
        return  # gated off (incl. tests) — nothing schedules
    if _scheduler:
        return
    tz = settings.APP_TIMEZONE
    _scheduler = BackgroundScheduler(daemon=True)
    # Phase 5 cron jobs (all in APP_TIMEZONE)
    _scheduler.add_job(nightly_utilization, CronTrigger(hour=2, minute=0, timezone=tz),
                       id="nightly-utilization")
    _scheduler.add_job(morning_briefs, CronTrigger(hour=8, minute=0, timezone=tz),
                       id="morning-briefs")
    _scheduler.add_job(evening_briefs, CronTrigger(hour=18, minute=0, timezone=tz),
                       id="evening-briefs")
    _scheduler.add_job(pre_one_on_one_rollups, CronTrigger(hour=17, minute=30, timezone=tz),
                       id="pre-one-on-one-rollups")
    # Existing microsoft sync (only does work when microsoft_enabled)
    _scheduler.add_job(sync_all_connected, "interval", minutes=30, id="ms-sync")
    _scheduler.start()
