from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import Account, add_user, register
from tests.product_helpers import create_product, move

pytestmark = pytest.mark.anyio


async def search(client: AsyncClient, user: Account, q: str, **params: str) -> list[str]:
    response = await client.get("/products", headers=user.headers, params={"q": q} | params)
    assert response.status_code == 200, response.text
    return [product["name"] for product in response.json()["items"]]


async def test_create_read_update(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin, name="Kalem", barcode="869", category="Ofis")
    url = f"/products/{product_id}"
    created = (await client.get(url, headers=admin.headers)).json()
    assert (created["unit"], created["current_stock"]) == ("adet", "0.000")

    patched = await client.patch(
        url, headers=admin.headers, json={"name": "Mavi Kalem", "barcode": None}
    )
    assert patched.status_code == 200
    body = patched.json()
    assert (body["name"], body["barcode"], body["category"]) == ("Mavi Kalem", None, "Ofis")
    assert body["updated_at"] > created["updated_at"]


@pytest.mark.parametrize(
    "body", [{"current_stock": 5}, {"name": None}, {"safety_stock": -1}, {"safety_stock": 0.0001}]
)
async def test_invalid_update_is_rejected(client: AsyncClient, body: dict[str, object]) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin)
    response = await client.patch(f"/products/{product_id}", headers=admin.headers, json=body)
    assert response.status_code == 422


async def test_sku_and_barcode_are_unique_per_tenant(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    first = await create_product(client, admin, sku="A1", barcode="111")
    second = await create_product(client, admin, sku="A2")
    for body in ({"sku": "A1", "name": "x"}, {"sku": "A3", "barcode": "111", "name": "x"}):
        response = await client.post("/products", headers=admin.headers, json=body)
        assert response.status_code == 409
    clash = await client.patch(f"/products/{second}", headers=admin.headers, json={"sku": "A1"})
    assert clash.status_code == 409 and "SKU" in clash.json()["detail"]

    await create_product(client, other, sku="A1", barcode="111")
    deleted = await client.delete(f"/products/{first}", headers=admin.headers)
    assert deleted.status_code == 204
    await create_product(client, admin, sku="A1", barcode="111")


async def test_soft_delete(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin, name="Silinecek")
    url = f"/products/{product_id}"
    await move(client, admin, product_id, "GİRİŞ", 1)
    assert (await client.delete(url, headers=admin.headers)).status_code == 409
    await move(client, admin, product_id, "ÇIKIŞ", 1)
    assert (await client.delete(url, headers=admin.headers)).status_code == 204

    assert (await client.get(url, headers=admin.headers)).status_code == 404
    assert (await client.delete(url, headers=admin.headers)).status_code == 404
    assert (await move(client, admin, product_id, "GİRİŞ", 1)).status_code == 404
    assert await search(client, admin, "silinecek") == []
    assert (await client.get("/products", headers=admin.headers)).json()["items"] == []
    history = await client.get(f"{url}/movements", headers=admin.headers)
    assert len(history.json()["items"]) == 2


async def test_other_tenants_product_is_invisible(client: AsyncClient) -> None:
    owner, attacker = await register(client), await register(client)
    product_id = await create_product(client, owner, name="Gizli Ürün", sku="GIZLI")
    url = f"/products/{product_id}"
    responses = [
        await client.get(url, headers=attacker.headers),
        await client.patch(url, headers=attacker.headers, json={"name": "x"}),
        await client.delete(url, headers=attacker.headers),
        await client.get(f"{url}/movements", headers=attacker.headers),
        await move(client, attacker, product_id, "GİRİŞ", 1),
        await client.get(f"/products/{uuid4()}", headers=attacker.headers),
    ]
    assert {(r.status_code, r.text) for r in responses} == {(404, responses[0].text)}
    assert await search(client, attacker, "gizli") == []
    assert (await client.get("/products", headers=attacker.headers)).json()["items"] == []
    assert await search(client, owner, "gizli") == ["Gizli Ürün"]


@pytest.mark.parametrize(
    ("role", "can_edit", "can_delete"),
    [("Admin", True, True), ("Depo_Sorumlusu", True, False), ("Analist", False, False)],
)
async def test_role_permissions(
    client: AsyncClient, role: str, can_edit: bool, can_delete: bool
) -> None:
    admin = await register(client)
    user = await add_user(client, admin, role)
    product_id = await create_product(client, admin)
    url, headers = f"/products/{product_id}", user.headers
    for path in ("/products", url, f"{url}/movements"):
        assert (await client.get(path, headers=headers)).status_code == 200
        assert (await client.get(path)).status_code == 401

    created = await client.post("/products", headers=headers, json={"sku": "Y", "name": "Y"})
    updated = await client.patch(url, headers=headers, json={"name": "Z"})
    counted = await move(client, user, product_id, "SAYIM_FARKI", 0)
    deleted = await client.delete(url, headers=headers)
    assert (created.status_code, updated.status_code, counted.status_code) == (
        (201, 200, 201) if can_edit else (403, 403, 403)
    )
    assert deleted.status_code == (204 if can_delete else 403)


@pytest.mark.parametrize("query", ["isik", "IŞIK", "ışık", "İŞİK", "Işi\u0307k", "gumus isik"])
async def test_search_ignores_case_and_turkish_letters(client: AsyncClient, query: str) -> None:
    admin = await register(client)
    await create_product(client, admin, name="GÜMÜŞ IŞIK")
    await create_product(client, admin, name="Masa")
    assert await search(client, admin, query) == ["GÜMÜŞ IŞIK"]


async def test_search_by_code_literal_wildcards_and_category(client: AsyncClient) -> None:
    admin = await register(client)
    await create_product(client, admin, name="A 50% indirim", sku="KOD_1", category="X")
    await create_product(client, admin, name="B 500 indirim", sku="KODA1", category="Y")
    await create_product(client, admin, name="C", sku="Z", barcode="8690001")
    await create_product(client, admin, name="D", sku="8690001-EK")
    assert await search(client, admin, "50%") == ["A 50% indirim"]
    assert await search(client, admin, "kod_1") == ["A 50% indirim"]
    assert await search(client, admin, "a\\") == []
    assert await search(client, admin, "indirim", category="Y") == ["B 500 indirim"]
    params = {"q": "indirim", "limit": "1"}
    first = (await client.get("/products", headers=admin.headers, params=params)).json()
    cursor = first["next_cursor"]
    assert await search(client, admin, "indirim", limit="1", cursor=cursor) == ["B 500 indirim"]
    assert await search(client, admin, "8690001") == ["C", "D"]
    too_short = await client.get("/products", headers=admin.headers, params={"q": "a"})
    assert too_short.status_code == 422
