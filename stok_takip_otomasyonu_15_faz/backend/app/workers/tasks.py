"""İşçi: celery -A app.workers.tasks worker --pool=solo

`solo` gereklidir: hesap kendi süreçlerini açar, `prefork` işçileri ise alt süreç açamaz.
"""

import asyncio
from functools import lru_cache
from uuid import UUID

from app.services.task_service import run_forecast_task
from app.workers.celery_app import FORECAST_TASK, celery_app, publish_forecast


@lru_cache
def _runner() -> asyncio.Runner:
    # Veritabanı havuzu bir olay döngüsüne bağlıdır; görevler aynı döngüyü paylaşır.
    return asyncio.Runner()


def forecast(tenant_id: str, task_id: str, attempt: int) -> None:
    tenant, task = UUID(tenant_id), UUID(task_id)
    delay = _runner().run(run_forecast_task(tenant, task, attempt))
    if delay is not None:
        publish_forecast(tenant, task, attempt + 1, delay)


app = celery_app
app.task(name=FORECAST_TASK)(forecast)
