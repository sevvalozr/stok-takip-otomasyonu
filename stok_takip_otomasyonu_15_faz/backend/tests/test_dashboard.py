import asyncio
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.cache import cached, invalidate_tenant
from app.core.redis import create_redis
from tests.auth_helpers import Account, add_user, register
from tests.import_helpers import upload
from tests.product_helpers import create_product, move

pytestmark = pytest.mark.anyio


class Value(BaseModel):
    number: int


async def panel(client: AsyncClient, user: Account, name: str = "summary") -> dict[str, Any]:
    response = await client.get(f"/dashboard/{name}", headers=user.headers)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def sell(client: AsyncClient, user: Account, product: str, quantity: int, price: str) -> None:
    body = {"product_id": product, "quantity": quantity, "unit_price": price}
    response = await client.post("/sales", headers=user.headers, json=body)
    assert response.status_code == 201, response.text


@pytest.fixture
async def panel_queries(api_engine: AsyncEngine) -> AsyncIterator[list[str]]:
    """Panelin veritabanında çalıştırdığı ürün sayımı sorguları."""
    seen: list[str] = []

    def listen(*args: Any) -> None:  # noqa: ANN401
        if "FILTER (WHERE products.current_stock < " in args[2]:
            seen.append(args[2])

    event.listen(api_engine.sync_engine, "before_cursor_execute", listen)
    yield seen
    event.remove(api_engine.sync_engine, "before_cursor_execute", listen)


async def test_dashboard_values(client: AsyncClient) -> None:
    admin = await register(client)
    first = await create_product(client, admin, sku="A", category="Kat", min_stock_threshold=8)
    second = await create_product(client, admin, sku="B")
    await create_product(client, admin, sku="C", category="Kat")
    for product in (first, second):
        await move(client, admin, product, "GİRİŞ", 10)
    await sell(client, admin, first, 3, "2.50")
    await sell(client, admin, second, 1, "10")
    unpriced = {"product_id": second, "quantity": 1}
    assert (await client.post("/sales", headers=admin.headers, json=unpriced)).status_code == 201

    summary = await panel(client, admin)
    counts = [summary[f"{name}_count"] for name in ("product", "low_stock", "out_of_stock")]
    assert counts == [3, 1, 1]
    current = {"quantity": "5.000", "revenue": "17.50", "unpriced_sales_count": 1}
    assert summary["current"] == current
    assert float(summary["previous"]["revenue"]) == 0
    assert summary["last_sale_date"] == summary["date_to"]
    categories = (await panel(client, admin, "categories"))["items"]
    assert [tuple(item.values()) for item in categories] == [("Kat", 2, 1), (None, 1, 0)]
    top = (await panel(client, admin, "top-products"))["items"]
    assert [(p["sku"], p["quantity"], p["revenue"]) for p in top] == [
        ("A", "3.000", "7.50"),
        ("B", "2.000", "10.00"),
    ]


async def test_periods_do_not_overlap(client: AsyncClient) -> None:
    admin = await register(client)
    await create_product(client, admin, sku="A")
    start = date.fromisoformat((await panel(client, admin))["date_from"])
    amounts = {0: 1, 1: 2, 30: 4, 31: 8}  # dönem başından kaç gün önce: miktar
    lines = [f"A;{start - timedelta(days=ago)};{n}" for ago, n in amounts.items()]
    content = "sku;satis_tarihi;miktar\n" + "\n".join(lines)
    assert (await upload(client, admin, "sales", content)).json()["created_count"] == 4
    summary = await panel(client, admin)
    assert (summary["current"]["quantity"], summary["previous"]["quantity"]) == ("1.000", "6.000")


async def test_cache_is_used_until_own_data_changes(
    client: AsyncClient, panel_queries: list[str]
) -> None:
    admin, other = await register(client), await register(client)
    viewer = await add_user(client, admin, "Analist")
    for user in (admin, viewer, admin, other, other):
        await panel(client, user)
    assert len(panel_queries) == 2  # firma başına bir

    product = await create_product(client, admin)
    assert (await panel(client, admin))["product_count"] == 1
    assert (await panel(client, other))["product_count"] == 0
    assert len(panel_queries) == 3  # diğer firmanın önbelleği korundu

    await move(client, admin, product, "GİRİŞ", 5)
    assert (await panel(client, admin))["out_of_stock_count"] == 0
    await sell(client, admin, product, 5, "1")
    summary = await panel(client, admin)
    assert (summary["out_of_stock_count"], summary["current"]["revenue"]) == (1, "5.00")
    await client.patch(
        f"/products/{product}", headers=admin.headers, json={"min_stock_threshold": 3}
    )
    assert (await panel(client, admin))["low_stock_count"] == 1
    await client.delete(f"/products/{product}", headers=admin.headers)
    assert (await panel(client, admin))["product_count"] == 0


async def test_only_committed_imports_clear_the_cache(
    client: AsyncClient, panel_queries: list[str]
) -> None:
    admin = await register(client)
    await panel(client, admin)
    await upload(client, admin, "products", "sku;ad\nA;B\n", dry_run=True)
    product = await create_product(client, admin)
    await panel(client, admin)
    panel_queries.clear()
    assert (await move(client, admin, product, "ÇIKIŞ", 5)).status_code == 409
    await upload(client, admin, "products", "sku;ad\nA;B\n", dry_run=True)
    await panel(client, admin)
    assert panel_queries == []
    await upload(client, admin, "products", "sku;ad\nA;B\n")
    assert (await panel(client, admin))["product_count"] == 2


async def test_parallel_requests_share_one_query(
    client: AsyncClient, panel_queries: list[str]
) -> None:
    admin = await register(client)
    await panel(client, admin, "top-products")  # sürüm anahtarı oluşsun
    results = await asyncio.gather(*(panel(client, admin) for _ in range(20)))
    assert len(panel_queries) == 1 and all(result == results[0] for result in results)


async def test_change_during_a_query_is_not_hidden(redis: Redis) -> None:
    tenant = uuid4()

    async def old() -> Value:
        await invalidate_tenant(tenant)  # sorgu sürerken başka bir istek veri değiştirdi
        return Value(number=1)

    async def new() -> Value:
        return Value(number=2)

    assert (await cached(tenant, "x", "p", Value, old)).number == 1
    assert (await cached(tenant, "x", "p", Value, new)).number == 2
    assert (await cached(tenant, "x", "p", Value, old)).number == 2


async def test_keys_are_tenant_scoped_and_expire(client: AsyncClient, redis: Redis) -> None:
    admin = await register(client)
    tenant = (await client.get("/auth/me", headers=admin.headers)).json()["tenant_id"]
    for name in ("summary", "categories", "top-products"):
        await panel(client, admin, name)
    keys = [key async for key in redis.scan_iter(f"tenant:{tenant}:*")]
    assert len(keys) == 4
    assert all([await redis.ttl(key) > 0 for key in keys])


async def test_dashboard_works_without_redis(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await register(client)
    monkeypatch.setattr("app.core.cache.get_redis", lambda: create_redis("redis://127.0.0.1:1/0"))
    await create_product(client, admin)
    assert (await panel(client, admin))["product_count"] == 1


async def test_dashboard_input(client: AsyncClient) -> None:
    admin = await register(client)
    for query in ("?days=8", "?days=x", "?tenant_id=1"):
        response = await client.get(f"/dashboard/summary{query}", headers=admin.headers)
        assert response.status_code == 422
    assert (await client.get("/dashboard/summary")).status_code == 401
