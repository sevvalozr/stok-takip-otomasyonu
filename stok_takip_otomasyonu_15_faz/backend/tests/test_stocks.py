import asyncio
from collections import Counter
from decimal import Decimal

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import Account, register
from tests.product_helpers import create_product, move, stock_of

pytestmark = pytest.mark.anyio


async def history(client: AsyncClient, user: Account, product_id: str) -> list[dict[str, str]]:
    response = await client.get(f"/products/{product_id}/movements?limit=100", headers=user.headers)
    result: list[dict[str, str]] = response.json()["items"]
    return result


async def test_movement_types_change_stock(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin)
    steps: list[tuple[str, object, str]] = [
        ("GİRİŞ", "10.5", "10.500"),
        ("ÇIKIŞ", 4, "6.500"),
        ("İADE", 1, "7.500"),
        ("SAYIM_FARKI", 5, "5.000"),
        ("SAYIM_FARKI", 8, "8.000"),
    ]
    for kind, amount, expected in steps:
        response = await move(client, admin, product_id, kind, amount)
        assert (response.status_code, response.json()["current_stock"]) == (201, expected)

    unchanged = await move(client, admin, product_id, "SAYIM_FARKI", 8)
    assert unchanged.json() == {"current_stock": "8.000", "movement": None}
    recorded = [
        (m["movement_type"], m["quantity"]) for m in await history(client, admin, product_id)
    ]
    assert recorded == [
        ("SAYIM_FARKI", "3.000"),
        ("SAYIM_FARKI", "-2.500"),
        ("İADE", "1.000"),
        ("ÇIKIŞ", "4.000"),
        ("GİRİŞ", "10.500"),
    ]


async def test_rejected_movement_writes_nothing(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin)
    await move(client, admin, product_id, "GİRİŞ", 5)
    assert (await move(client, admin, product_id, "ÇIKIŞ", "5.001")).status_code == 409
    assert (await move(client, admin, product_id, "GİRİŞ", "99999999999.999")).status_code == 409
    for amount in (0, -1, "0.0001", "NaN", "Infinity"):
        assert (await move(client, admin, product_id, "GİRİŞ", amount)).status_code == 422
    assert (await move(client, admin, product_id, "YOK", 1)).status_code == 422
    assert await stock_of(client, admin, product_id) == "5.000"
    assert len(await history(client, admin, product_id)) == 1


@pytest.mark.parametrize(("initial", "succeeded"), [(150, 100), (60, 60)])
async def test_100_concurrent_withdrawals_stay_consistent(
    client: AsyncClient, initial: int, succeeded: int
) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin)
    await move(client, admin, product_id, "GİRİŞ", initial)

    responses = await asyncio.gather(
        *(move(client, admin, product_id, "ÇIKIŞ", 1) for _ in range(100))
    )
    counts = Counter(response.status_code for response in responses)
    assert (counts[201], counts[409]) == (succeeded, 100 - succeeded)

    balances = sorted(Decimal(r.json()["current_stock"]) for r in responses if r.is_success)
    assert balances == [Decimal(n) for n in range(initial - succeeded, initial)]
    assert Decimal(await stock_of(client, admin, product_id)) == initial - succeeded
    movements = await history(client, admin, product_id)
    assert sum(m["movement_type"] == "ÇIKIŞ" for m in movements) >= min(succeeded, 99)
