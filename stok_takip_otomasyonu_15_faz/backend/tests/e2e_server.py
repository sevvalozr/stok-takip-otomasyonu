"""Arayüzün uçtan uca testleri için API: python -m tests.e2e_server

Test veritabanını silip kurar ve 10.000 ürünlük bir firma ekler. Geliştirme verisine dokunmaz.
"""

import asyncio
import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from redis.asyncio import Redis
from sqlalchemy import insert, make_url

DATABASE = "stok_takip_test"
REDIS_DATABASE = "9"
SLUG, EMAIL, PASSWORD = "e2e-firma", "admin@example.com", "dogru-parola-123"
PRODUCT_COUNT = 10_000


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


async def _seed() -> None:
    from app.auth.accounts import register_tenant
    from app.auth.tokens import decode_access_token
    from app.core.config import get_settings
    from app.database import get_engine, tenant_session
    from app.models import Product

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
    await get_engine().dispose()


def main() -> None:
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["url"] = make_url(_use_test_services())
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    asyncio.run(_seed())
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
