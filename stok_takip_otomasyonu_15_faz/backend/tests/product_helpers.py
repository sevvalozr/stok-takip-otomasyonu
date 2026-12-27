from uuid import uuid4

from httpx2 import AsyncClient, Response

from tests.auth_helpers import Account


async def create_product(client: AsyncClient, user: Account, **fields: object) -> str:
    body = {"sku": uuid4().hex, "name": "Ürün"} | fields
    response = await client.post("/products", headers=user.headers, json=body)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def move(
    client: AsyncClient, user: Account, product_id: str, kind: str, amount: object
) -> Response:
    field = "counted_quantity" if kind == "SAYIM_FARKI" else "quantity"
    return await client.post(
        f"/products/{product_id}/movements",
        headers=user.headers,
        json={"movement_type": kind, field: amount},
    )


async def stock_of(client: AsyncClient, user: Account, product_id: str) -> str:
    response = await client.get(f"/products/{product_id}", headers=user.headers)
    return str(response.json()["current_stock"])
