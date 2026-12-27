import asyncio
from typing import Any

import pytest
from httpx2 import ASGITransport, AsyncClient
from starlette.responses import PlainTextResponse
from starlette.types import Receive, Scope, Send

from app.core.pagination import encode_cursor
from app.middleware.compression import CompressionMiddleware
from tests.auth_helpers import Account, add_user, register
from tests.import_helpers import get, upload
from tests.product_helpers import create_product, move, stock_of

pytestmark = pytest.mark.anyio


async def walk(client: AsyncClient, user: Account, path: str, limit: int) -> list[dict[str, Any]]:
    """Tüm sayfaları imleçle gezer."""
    items: list[dict[str, Any]] = []
    path += ("&" if "?" in path else "?") + f"limit={limit}"
    cursor = ""
    while True:
        response = await client.get(path + cursor, headers=user.headers)
        assert response.status_code == 200, response.text
        page = response.json()
        items += page["items"]
        assert len(page["items"]) <= limit
        if page["next_cursor"] is None:
            return items
        cursor = f"&cursor={page['next_cursor']}"


async def test_sale_updates_stock_history_and_audit(client: AsyncClient) -> None:
    admin = await register(client)
    product = await create_product(client, admin, min_stock_threshold=8)
    await move(client, admin, product, "GİRİŞ", 10)
    body = {"product_id": product, "quantity": "2.5", "unit_price": "3.99"}
    response = await client.post("/sales", headers=admin.headers, json=body)
    assert (response.status_code, response.json()["current_stock"]) == (201, "7.500")
    (sale,) = await get(client, admin, "/sales")
    assert sale == response.json()["sale"]
    movement = (await get(client, admin, f"/products/{product}/movements"))[0]
    assert (movement["movement_type"], movement["quantity"]) == ("ÇIKIŞ", "2.500")
    assert len(await get(client, admin, "/notifications")) == 1
    assert len(await get(client, admin, f"/audit-logs?entity_id={sale['id']}")) == 1


async def test_rejected_sales_leave_no_trace(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    analyst = await add_user(client, admin, "Analist")
    product = await create_product(client, admin)
    await move(client, admin, product, "GİRİŞ", 1)
    valid = {"product_id": product, "quantity": 1}
    for user, body, expected in (
        (admin, valid | {"quantity": 2}, 409),
        (admin, valid | {"quantity": 0}, 422),
        (admin, valid | {"unit_price": -1}, 422),
        (admin, valid | {"unit_price": "1.234"}, 422),
        (admin, valid | {"sale_date": "2020-01-01"}, 422),
        (analyst, valid, 403),
        (other, valid, 404),
    ):
        response = await client.post("/sales", headers=user.headers, json=body)
        assert response.status_code == expected, body
    assert await get(client, admin, "/sales") == []
    assert await stock_of(client, admin, product) == "1.000"


async def test_concurrent_sales_never_oversell(client: AsyncClient) -> None:
    admin = await register(client)
    product = await create_product(client, admin)
    await move(client, admin, product, "GİRİŞ", 5)
    body = {"product_id": product, "quantity": 1}
    responses = await asyncio.gather(
        *(client.post("/sales", headers=admin.headers, json=body) for _ in range(20))
    )
    assert sorted(r.status_code for r in responses) == [201] * 5 + [409] * 15
    assert len(await get(client, admin, "/sales")) == 5


async def test_cursor_walks_every_row_once(client: AsyncClient) -> None:
    admin = await register(client)
    products = "sku;ad;baslangic_stogu\n" + "".join(f"P{i};Ad;1\n" for i in range(25))
    await upload(client, admin, "products", products)
    days = ("2025-01-01", "2025-01-02", "2025-01-02")
    sales = "sku;satis_tarihi;miktar\n" + "".join(
        f"P{i};{days[i % 3]};{i + 1}\n" for i in range(25)
    )
    await upload(client, admin, "sales", sales)
    # Aktarımın denetim kayıtları aynı ana sahiptir; sayfa sınırı bu kayıtların ortasına düşer.
    for path, count in (("/products", 25), ("/sales", 25), ("/audit-logs", 53)):
        items = await walk(client, admin, path, 7)
        assert (len(items), len({item["id"] for item in items})) == (count, count), path
    dates = [item["sale_date"] for item in await walk(client, admin, "/sales", 7)]
    assert dates == sorted(dates, reverse=True)
    filtered = await walk(client, admin, "/sales?date_from=2025-01-01&date_to=2025-01-01", 4)
    assert len(filtered) == 9


async def test_new_rows_do_not_shift_pages(client: AsyncClient) -> None:
    admin = await register(client)
    product = await create_product(client, admin)
    for amount in range(1, 5):
        await move(client, admin, product, "GİRİŞ", amount)
    url = f"/products/{product}/movements"
    first = (await client.get(f"{url}?limit=2", headers=admin.headers)).json()
    await move(client, admin, product, "GİRİŞ", 99)
    second = await client.get(f"{url}?cursor={first['next_cursor']}", headers=admin.headers)
    amounts = [item["quantity"] for item in first["items"] + second.json()["items"]]
    assert amounts == ["4.000", "3.000", "2.000", "1.000"]


@pytest.mark.parametrize(
    "cursor",
    [
        "x",
        "!!",
        "ş",
        encode_cursor([]),
        encode_cursor(["2025-01-01"]),
        encode_cursor([1, 2]),
        encode_cursor(["0001-01-01T00:01:00+14:00", "0" * 32]),
        encode_cursor([-1]),
        encode_cursor([10**30]),
    ],
)
@pytest.mark.parametrize("path", ["/products", "/products?q=ab", "/sales", "/audit-logs"])
async def test_invalid_cursor_is_rejected(client: AsyncClient, path: str, cursor: str) -> None:
    admin = await register(client)
    response = await client.get(path, headers=admin.headers, params={"cursor": cursor})
    assert response.status_code == 422, response.text


async def test_cursor_does_not_reveal_other_tenants(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    for _ in range(3):
        await create_product(client, admin)
    first = (await client.get("/products?limit=1", headers=admin.headers)).json()
    leaked = await get(client, other, f"/products?cursor={first['next_cursor']}")
    assert leaked == []


async def test_compression(client: AsyncClient) -> None:
    admin = await register(client)
    await upload(client, admin, "products", "sku;ad\n" + "".join(f"P{i};Ad\n" for i in range(30)))
    large = await client.get("/products", headers=admin.headers)
    assert large.headers["content-encoding"] == "gzip" and len(large.json()["items"]) == 30
    small = await client.get("/products?limit=1", headers=admin.headers)
    assert "content-encoding" not in small.headers


async def test_auth_responses_are_never_compressed() -> None:
    async def large_response(scope: Scope, receive: Receive, send: Send) -> None:
        await PlainTextResponse("x" * 5000)(scope, receive, send)

    app = CompressionMiddleware(large_response)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as http:
        encodings = [
            (await http.get(path)).headers.get("content-encoding") for path in ("/x", "/auth/login")
        ]
    assert encodings == ["gzip", None]
