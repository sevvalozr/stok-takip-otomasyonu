"""Celery ayarları. API yalnızca bu modülü yükler; görev kodu `app.workers.tasks` içindedir."""

import ctypes
import os
import sys
from logging.config import dictConfig
from uuid import UUID

from celery import Celery
from celery.signals import setup_logging, worker_init, worker_ready
from prometheus_client import start_http_server

from app.core.config import get_settings
from app.core.logs import LOG_CONFIG
from app.core.monitoring import start_monitoring

FORECAST_TASK = "forecast"

celery_app = Celery("stok-takip", broker=get_settings().redis_url.get_secret_value())
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    # Durum PostgreSQL'de tutulur. İşçi ölürse görev kendiliğinden yinelenmez;
    # yaşam sinyali kesilir ve kullanıcı yeniden başlatır.
    task_ignore_result=True,
    task_default_queue="stok-takip",
    worker_prefetch_multiplier=1,
    worker_enable_remote_control=False,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 1},
)


def publish_forecast(tenant_id: UUID, task_id: UUID, attempt: int, delay: int = 0) -> None:
    """Kuyruğa yalnızca kimlikler yazılır. Redis'e ulaşılamazsa hata verir."""
    celery_app.send_task(
        FORECAST_TASK,
        args=[str(tenant_id), str(task_id), attempt],
        countdown=delay or None,
        retry=False,
    )


@setup_logging.connect  # type: ignore[untyped-decorator]
def _configure_logging(**_: object) -> None:
    dictConfig(LOG_CONFIG)


@worker_ready.connect  # type: ignore[untyped-decorator]
def _start_monitoring(**_: object) -> None:
    start_monitoring()
    # Yalnızca iç ağdan okunur; port verilmezse açılmaz
    if port := os.environ.get("WORKER_METRICS_PORT"):
        start_http_server(int(port))


@worker_init.connect  # type: ignore[untyped-decorator]
def _lower_priority(**_: object) -> None:
    """Hesap işlemciyi doldururken API öncelikli kalır; açılan alt süreçler de bunu devralır."""
    if sys.platform == "win32":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        below_normal = 0x4000
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), below_normal)
    else:
        os.nice(10)
