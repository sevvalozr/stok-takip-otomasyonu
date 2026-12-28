"""Sentry hata bildirimi; `SENTRY_DSN` boşsa tamamen kapalıdır."""

import logging
from typing import TYPE_CHECKING, cast

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import get_settings
from app.core.logs import mask

if TYPE_CHECKING:
    from sentry_sdk.types import Event, Hint

# `vars`: hata anındaki yerel değişkenler; parola veya müşteri verisi içerebilir
_DROPPED = frozenset({"request", "user", "server_name", "breadcrumbs", "extra", "modules", "vars"})


def _clean(value: object) -> object:
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items() if key not in _DROPPED}
    if isinstance(value, list | tuple):
        return [_clean(item) for item in value]
    return value


def scrub(event: "Event", _hint: "Hint") -> "Event":
    """İstek, kullanıcı ve günlük geçmişi hiç gönderilmez; kalan metinler maskelenir."""
    return cast("Event", _clean(event))


def start_monitoring() -> None:
    settings = get_settings()
    if settings.sentry_dsn is None:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.environment,
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "stack_frame_variables": False,
            "database_query_data": False,
            "queues": False,
        },
        max_request_body_size="never",
        max_breadcrumbs=0,
        auto_session_tracking=False,
        # Yakalanan hatalar da günlüğe yazılır ve oradan gönderilir. `level` kapalıdır:
        # sıradan günlük satırları `scrub` süzgecinden geçmeden giderdi.
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        traces_sample_rate=0,
        before_send=scrub,
    )
