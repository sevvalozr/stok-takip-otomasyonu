"""Yük testi verisi: 100 firma, 5.000 oturum, 20.000 ürün, 90 günlük satış ve tahmin.

Yalnızca deneme kurulumunda, API konteynerinde çalışır (bkz. run.sh). Oturum anahtarlarını
standart çıktıya yazar. Anahtarlar 15 dakika geçerlidir; ikinci çalıştırma yalnızca yeniler.
"""

import asyncio
import json
import sys

from sqlalchemy import select, text

from app.auth.sessions import open_session
from app.database import find_tenant_id, tenant_session
from app.models import Product, Tenant, User
from uuid import UUID, uuid4

TENANTS, USERS, PRODUCTS, DAYS = 100, 50, 200, 90

FILL = (
    """INSERT INTO users (tenant_id, email, password_hash, role)
    SELECT :tenant, 'yuk' || n || '@example.com', 'x', 'Depo_Sorumlusu'
    FROM generate_series(1, :users) n""",
    """INSERT INTO products (tenant_id, sku, name, category, current_stock, min_stock_threshold,
    lead_time_days)
    SELECT :tenant, 'YUK-' || n, 'Yük ürünü ' || n, 'Kategori ' || n % 8, 1000 + n, 20, 7
    FROM generate_series(1, :products) n""",
    """INSERT INTO sales_history (tenant_id, product_id, sale_date, quantity, unit_price)
    SELECT :tenant, p.id, current_date - d, 1 + (d * 7 + p.current_stock::int) % 9, 25
    FROM products p, generate_series(1, :days) d""",
    """INSERT INTO forecast_totals (tenant_id, product_id, start_date, lower_7, expected_7,
    upper_7, lower_30, expected_30, upper_30, lower_90, expected_90, upper_90, method,
    low_confidence, model_version)
    SELECT :tenant, id, current_date, 20, 35, 50, 90, 150, 210, 270, 450, 630, 'test', false,
    'yuk' FROM products""",
)


async def _fill(slug: str) -> UUID:
    tenant_id = uuid4()
    values = {"tenant": tenant_id, "users": USERS, "products": PRODUCTS, "days": DAYS}
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Yük Testi", slug=slug))
        await session.flush()
        for statement in FILL:
            names = set(values) if ":" in statement else set()
            used = {name: values[name] for name in names if f":{name}" in statement}
            await session.execute(text(statement), used)
    return tenant_id


async def _prepare(number: int, slots: asyncio.Semaphore) -> list[dict[str, object]]:
    slug = f"yuk-{number}"
    async with slots:
        tenant_id = await find_tenant_id(slug) or await _fill(slug)
        async with tenant_session(tenant_id) as session:
            users = list(await session.scalars(select(User)))
            products = list(await session.scalars(select(Product.id).order_by(Product.sku)))
            return [
                {
                    "token": open_session(session, user).access_token,
                    # Her kullanıcı kendi ürünlerine yazar; hepsi aynı satırı kilitlemez
                    "products": [str(item) for item in products[index % 50 * 4 :][:4]],
                }
                for index, user in enumerate(users)
            ]


async def main() -> None:
    slots = asyncio.Semaphore(4)
    groups = await asyncio.gather(*(_prepare(n, slots) for n in range(TENANTS)))
    json.dump([user for group in groups for user in group], sys.stdout)


asyncio.run(main())
