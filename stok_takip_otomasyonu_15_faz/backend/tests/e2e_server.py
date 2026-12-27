"""Arayüzün uçtan uca testleri için API: python -m tests.e2e_server

Test veritabanını silip kurar ve iki firma ekler: biri 10.000 ürünlü, diğeri
satış geçmişi ve tahmini olan. Geliştirme verisine dokunmaz.
"""

import asyncio
import os
from pathlib import Path
from uuid import UUID

import uvicorn
from alembic import command
from alembic.config import Config
from redis.asyncio import Redis
from sqlalchemy import insert, make_url

DATABASE = "stok_takip_test"
REDIS_DATABASE = "9"
SLUG, EMAIL, PASSWORD = "e2e-firma", "admin@example.com", "dogru-parola-123"
PRODUCT_COUNT = 10_000
FORECAST_SLUG, FORECAST_PRODUCTS = "e2e-tahmin", 6


def _use_test_services() -> str:
    from app.core.config import MigrationSettings, Settings

    settings = Settings()
    for name, value, database in (
        ("DATABASE_URL", settings.database_url, DATABASE),
        ("REDIS_URL", settings.redis_url, REDIS_DATABASE),
    ):
        url = make_url(value.get_secret_value()).set(database=database)
        os.environ[name] = url.render_as_string(hide_password=False)
    owner = make_url(MigrationSettings().migration_database_url.get_secret_value())
    return owner.set(database=DATABASE).render_as_string(hide_password=False)


def _run_forecasts_in_process(except_tenant: UUID) -> None:
    """Testte ayrı işçi yoktur; görevler sunucunun içinde çalışır.

    Tahmin firmasının görevi çalışmaz: ilerlemesini test kendisi belirler.
    """
    from anyio import from_thread

    from app.services import task_service

    running: set[asyncio.Task[int | None]] = set()

    def start(tenant_id: UUID, task_id: UUID, attempt: int) -> None:
        if tenant_id == except_tenant:
            return
        task = asyncio.create_task(task_service.run_forecast_task(tenant_id, task_id, attempt))
        running.add(task)
        task.add_done_callback(running.discard)

    def publish(tenant_id: UUID, task_id: UUID, attempt: int, delay: int = 0) -> None:
        from_thread.run_sync(start, tenant_id, task_id, attempt)

    setattr(task_service, "publish_forecast", publish)  # noqa: B010


async def _seed() -> UUID:
    from app.auth.accounts import register_tenant
    from app.auth.tokens import decode_access_token
    from app.core.config import get_settings
    from app.core.redis import get_redis
    from app.database import get_engine, tenant_session
    from app.models import Product
    from app.services.forecast_service import generate_forecasts
    from tests.demo_data import add_demo_data

    async with Redis.from_url(get_settings().redis_url.get_secret_value()) as redis:
        await redis.flushdb()
    tokens = await register_tenant("E2E Firma", SLUG, EMAIL, PASSWORD, None)
    claims = decode_access_token(tokens.access_token)
    assert claims
    rows = [
        {
            "tenant_id": claims.tid,
            "sku": f"SKU-{number:05}",
            "barcode": f"869{number:010}",
            "name": f"Örnek ürün {number:05}",
            "category": f"Kategori {number % 8}",
            "current_stock": number % 200,
            "min_stock_threshold": 20,
        }
        for number in range(PRODUCT_COUNT)
    ]
    async with tenant_session(claims.tid) as session:
        await session.execute(insert(Product), rows)
    tokens = await register_tenant("E2E Tahmin", FORECAST_SLUG, EMAIL, PASSWORD, None)
    claims = decode_access_token(tokens.access_token)
    assert claims
    await add_demo_data(claims.tid, FORECAST_PRODUCTS)
    await generate_forecasts(claims.tid, workers=2)
    async with tenant_session(claims.tid) as session:
        # Satışı da tahmini de olmayan ürün
        session.add(Product(tenant_id=claims.tid, sku="BOS-1", name="Yeni ürün"))
    await get_engine().dispose()
    # Sunucu kendi olay döngüsünde yeni bağlantı açar
    await get_redis().aclose()
    get_redis.cache_clear()
    return claims.tid


def main() -> None:
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["url"] = make_url(_use_test_services())
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    _run_forecasts_in_process(except_tenant=asyncio.run(_seed()))
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
