from datetime import date, datetime
from zoneinfo import ZoneInfo


def today() -> date:
    """Satış günleri sunucunun değil, Türkiye'nin takvimine göredir."""
    return datetime.now(ZoneInfo("Europe/Istanbul")).date()
