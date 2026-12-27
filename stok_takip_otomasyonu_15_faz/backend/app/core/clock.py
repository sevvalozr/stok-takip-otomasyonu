from datetime import date, datetime
from zoneinfo import ZoneInfo


def now() -> datetime:
    return datetime.now(ZoneInfo("Europe/Istanbul"))


def today() -> date:
    """Satış günleri sunucunun değil, Türkiye'nin takvimine göredir."""
    return now().date()
