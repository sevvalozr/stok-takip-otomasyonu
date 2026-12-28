"""Üretim sunucusu: python -m app.serve"""

import os
from pathlib import Path

import uvicorn

from app.core.config import get_settings
from app.core.logs import LOG_CONFIG


def main() -> None:
    settings = get_settings()
    # Süreçlerin ölçüm dosyaları; klasör yoksa her istek hata verir
    if folder := os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        Path(folder).mkdir(parents=True, exist_ok=True)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",  # konteyner ağı; dışarıya yalnızca Nginx açıktır
        port=8000,
        workers=settings.api_workers,
        # Erişim günlüğünü Nginx tutar; adresteki arama metni burada yazılırdı
        access_log=False,
        log_config=LOG_CONFIG,
        # X-Forwarded-For yalnızca bu adresten gelirse okunur
        proxy_headers=bool(settings.trusted_proxy),
        forwarded_allow_ips=settings.trusted_proxy,
        server_header=False,
        timeout_graceful_shutdown=20,
    )


if __name__ == "__main__":
    main()
