import asyncio
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import Account, add_user, register
from tests.product_helpers import create_product, move

pytestmark = pytest.mark.anyio


async def notifications(
    client: AsyncClient, user: Account, query: str = ""
) -> list[dict[str, Any]]:
    response = await client.get(f"/notifications{query}", headers=user.headers)
    assert response.status_code == 200, response.text
    result: list[dict[str, Any]] = response.json()["items"]
    return result


async def low_stock_product(client: AsyncClient, admin: Account, stock: int) -> str:
    product_id = await create_product(
        client, admin, name="Vida", sku="V1", min_stock_threshold=10, safety_stock=4
    )
    await move(client, admin, product_id, "GİRİŞ", stock)
    return product_id


async def test_notifies_once_per_level(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await low_stock_product(client, admin, 12)
    # (hareket, miktar, o ana kadarki bildirim sayısı)
    steps = [
        ("ÇIKIŞ", 2, 0),  # 10: eşiğe eşit, uyarı yok
        ("ÇIKIŞ", 1, 1),  # 9: eşiğin altı
        ("ÇIKIŞ", 1, 1),  # 8: seviye aynı
        ("ÇIKIŞ", 5, 2),  # 3: emniyet stoğunun altı, acil
        ("GİRİŞ", 1, 2),  # 4: iyileşme uyarı üretmez
        ("GİRİŞ", 20, 2),  # 24: toparlandı
        ("SAYIM_FARKI", 9, 3),  # sayım da uyarı üretir
    ]
    for kind, amount, expected in steps:
        assert (await move(client, admin, product_id, kind, amount)).status_code == 201
        assert len(await notifications(client, admin)) == expected, (kind, amount)

    newest_first = await notifications(client, admin)
    assert [item["is_urgent"] for item in newest_first] == [False, True, False]
    assert newest_first[-1]["product_id"] == product_id
    assert newest_first[-1]["data"] == {
        "sku": "V1",
        "name": "Vida",
        "current_stock": "9.000",
        "min_stock_threshold": "10.000",
        "safety_stock": "4.000",
    }


async def test_zero_threshold_never_notifies(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin, safety_stock=5)
    await move(client, admin, product_id, "GİRİŞ", 1)
    await move(client, admin, product_id, "ÇIKIŞ", 1)
    assert await notifications(client, admin) == []


async def test_concurrent_withdrawals_notify_once(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin, min_stock_threshold=50)
    await move(client, admin, product_id, "GİRİŞ", 100)
    responses = await asyncio.gather(
        *(move(client, admin, product_id, "ÇIKIŞ", 1) for _ in range(100))
    )
    assert {response.status_code for response in responses} == {201}
    (only,) = await notifications(client, admin)
    assert only["data"]["current_stock"] == "49.000"
    logs = await client.get("/audit-logs?action=stock.movement&limit=100", headers=admin.headers)
    balances = [float(log["new_value"]["current_stock"]) for log in logs.json()["items"]]
    assert balances == list(range(100))


async def test_mark_read_and_roles(client: AsyncClient) -> None:
    admin = await register(client)
    editor = await add_user(client, admin, "Depo_Sorumlusu")
    analyst = await add_user(client, admin, "Analist")
    product_id = await low_stock_product(client, admin, 10)
    await move(client, admin, product_id, "ÇIKIŞ", 1)
    (item,) = await notifications(client, analyst, "?unread=true")
    url = f"/notifications/{item['id']}/read"

    assert (await client.post(url, headers=analyst.headers)).status_code == 403
    first = (await client.post(url, headers=editor.headers)).json()
    editor_id = (await client.get("/auth/me", headers=editor.headers)).json()["user_id"]
    assert first["read_by"] == editor_id and first["read_at"]
    assert (await client.post(url, headers=admin.headers)).json() == first
    assert await notifications(client, admin, "?unread=true") == []
    assert len(await notifications(client, admin)) == 1


async def test_other_tenant_cannot_see_or_read(client: AsyncClient) -> None:
    owner, other = await register(client), await register(client)
    product_id = await low_stock_product(client, owner, 10)
    await move(client, owner, product_id, "ÇIKIŞ", 1)
    (item,) = await notifications(client, owner)
    assert await notifications(client, other) == []
    for notification_id in (item["id"], uuid4()):
        response = await client.post(
            f"/notifications/{notification_id}/read", headers=other.headers
        )
        assert response.status_code == 404
    assert (await notifications(client, owner))[0]["read_at"] is None


async def test_low_stock_filter(client: AsyncClient) -> None:
    admin = await register(client)
    low = await low_stock_product(client, admin, 9)
    await create_product(client, admin, name="Yeterli")
    listed = await client.get("/products?low_stock=true", headers=admin.headers)
    assert [product["id"] for product in listed.json()["items"]] == [low]
    combined = await client.get("/products?low_stock=true&q=vida", headers=admin.headers)
    assert combined.status_code == 422


async def test_mark_all_read_keeps_unseen_and_other_tenants(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    analyst = await add_user(client, admin, "Analist")
    await low_stock_product(client, other, 12)
    product_id = await low_stock_product(client, admin, 12)
    await move(client, admin, product_id, "ÇIKIŞ", 3)
    other_product = (await client.get("/products", headers=other.headers)).json()["items"][0]["id"]
    await move(client, other, other_product, "ÇIKIŞ", 3)
    (seen,) = await notifications(client, admin)
    await move(client, admin, product_id, "ÇIKIŞ", 6)  # liste açıkken gelen yeni uyarı

    body = {"until": seen["created_at"]}
    url = "/notifications/read-all"
    assert (await client.post(url, headers=analyst.headers, json=body)).status_code == 403
    assert (await client.post(url, headers=admin.headers, json={})).status_code == 422
    assert (await client.post(url, headers=admin.headers, json=body)).status_code == 204
    (unread,) = await notifications(client, admin, "?unread=true")
    assert unread["is_urgent"] is True
    assert len(await notifications(client, other, "?unread=true")) == 1
