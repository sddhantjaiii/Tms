from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from app.core.config import get_settings


def today_key() -> date:
    return datetime.now(ZoneInfo(get_settings().APP_TIMEZONE)).date()


def month_key(d: date | None = None) -> date:
    d = d or today_key()
    return d.replace(day=1)


def shift_month(d: date, delta: int) -> date:
    y, m = d.year, d.month - 1 + delta
    return date(y + m // 12, m % 12 + 1, 1)


def shift_date(d: date, delta: int) -> date:
    return d + timedelta(days=delta)
