"""Süresi dolan kişisel verileri siler: python -m app.maintenance [--daily]

Tablo sahibi rolle çalışır; API'nin bu silmelere yetkisi yoktur. `--daily` verilirse
açık kalır ve her gece tekrarlar.
"""

import asyncio
import logging
import sys
from datetime import datetime, time, timedelta
from logging.config import dictConfig
from uuid import UUID

from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy import TextClause, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.clock import now
from app.core.config import ENV_CONFIG, MigrationSettings
from app.core.logs import LOG_CONFIG
from app.database import tenant_session
from app.models import Tenant

_RUN_AT = time(3, 30)
_logger = logging.getLogger(__name__)


class RetentionSettings(BaseSettings):
    """Saklama süreleri (gün). Alt sınırları veritabanı tetikleyicisi de uygular."""

    model_config = ENV_CONFIG

    retention_audit_ip_days: int = Field(default=180, ge=90)
    retention_audit_days: int = Field(default=730, ge=90)
    retention_session_days: int = Field(default=30, ge=1)
    retention_notification_days: int = Field(default=365, ge=30)


_CUTOFF = "now() - make_interval(days => :days)"


def _steps(settings: RetentionSettings) -> tuple[tuple[str, TextClause, int], ...]:
    session_days = settings.retention_session_days
    return (
        (
            "denetim kaydı",
            text(f"DELETE FROM audit_logs WHERE created_at < {_CUTOFF}"),
            settings.retention_audit_days,
        ),
        (
            "IP adresi",
            text(
                "UPDATE audit_logs SET ip_address = NULL "
                f"WHERE ip_address IS NOT NULL AND created_at < {_CUTOFF}"
            ),
            settings.retention_audit_ip_days,
        ),
        (
            "oturum",
            text(f"DELETE FROM refresh_tokens WHERE least(expires_at, revoked_at) < {_CUTOFF}"),
            session_days,
        ),
        (
            "parola sıfırlama",
            text(f"DELETE FROM password_reset_tokens WHERE expires_at < {_CUTOFF}"),
            session_days,
        ),
        (
            "bildirim",
            text(f"DELETE FROM notifications WHERE created_at < {_CUTOFF}"),
            settings.retention_notification_days,
        ),
    )


async def _tenant_ids(engine: AsyncEngine) -> list[UUID]:
    async with engine.connect() as connection:
        return list(await connection.scalars(select(Tenant.id)))


async def purge(engine: AsyncEngine, settings: RetentionSettings) -> dict[str, int]:
    """Her firma kendi işleminde temizlenir; silinen kayıt sayılarını döndürür."""
    totals: dict[str, int] = {}
    for tenant_id in await _tenant_ids(engine):
        async with tenant_session(tenant_id, engine) as session:
            connection = await session.connection()
            for name, statement, days in _steps(settings):
                result = await connection.execute(statement, {"days": days})
                totals[name] = totals.get(name, 0) + result.rowcount
    return totals


async def _run_once() -> None:
    url = MigrationSettings().migration_database_url.get_secret_value()
    engine = create_async_engine(url, poolclass=NullPool, hide_parameters=True)
    try:
        totals = await purge(engine, RetentionSettings())
    finally:
        await engine.dispose()
    _logger.info("Süresi dolanlar silindi: %s", totals)


def seconds_until(moment: datetime, run_at: time) -> float:
    target = moment.replace(hour=run_at.hour, minute=run_at.minute, second=0, microsecond=0)
    if target <= moment:
        target += timedelta(days=1)
    return (target - moment).total_seconds()


async def _daily() -> None:
    while True:
        await asyncio.sleep(seconds_until(now(), _RUN_AT))
        try:
            await _run_once()
        except Exception:
            _logger.exception("Temizlik tamamlanamadı; yarın yeniden denenecek")


if __name__ == "__main__":
    dictConfig(LOG_CONFIG)
    asyncio.run(_daily() if "--daily" in sys.argv[1:] else _run_once())
