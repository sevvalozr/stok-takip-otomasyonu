"""Prometheus ölçümleri. Etiketlerde firma, kullanıcı veya kayıt kimliği bulunmaz."""

import os
from time import perf_counter

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.multiprocess import MultiProcessCollector
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

METRICS_PATH = "/metrics"
_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.2, 0.35, 0.5, 1, 2.5, 5, 10, 30)
_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"})

REQUESTS = Histogram(
    "http_request_duration_seconds",
    "HTTP istek süresi",
    ("method", "route", "status"),
    buckets=_BUCKETS,
)
FORECASTS = Counter("forecast_tasks_total", "Sonuçlanan tahmin görevleri", ("status",))
for _status in ("completed", "failed"):
    # Sıfırdan başlamazsa Prometheus ilk hatayı artış saymaz ve uyarı gelmez
    FORECASTS.labels(_status)


def _render() -> bytes:
    if "PROMETHEUS_MULTIPROC_DIR" not in os.environ:
        return generate_latest(REGISTRY)
    # Her süreç kendi dosyasına yazar; istek hangisine gelirse gelsin toplam gösterilir
    registry = CollectorRegistry()
    MultiProcessCollector(registry)  # type: ignore[no-untyped-call]
    return generate_latest(registry)


class MetricsMiddleware:
    """En dışta çalışır; `/metrics` yalnızca iç ağdan okunur (Nginx dışarıya kapatır)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope["path"] == METRICS_PATH:
            await Response(_render(), media_type=CONTENT_TYPE_LATEST)(scope, receive, send)
            return
        status = 500
        started = perf_counter()

        async def track(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, track)
        finally:
            route = scope.get("route")
            # Adresin kendisi yazılırsa hem kimlikler sızar hem etiket sayısı sınırsız büyür
            path = getattr(route, "path", "diğer")
            method = scope["method"] if scope["method"] in _METHODS else "diğer"
            REQUESTS.labels(method, path, str(status)).observe(perf_counter() - started)
