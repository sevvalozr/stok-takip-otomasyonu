import asyncio
from collections.abc import AsyncIterator

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import add_user, register
from tests.import_helpers import get, upload, xlsx
from tests.product_helpers import create_product, move

pytestmark = pytest.mark.anyio


PRODUCTS = """sku;barkod;ad;kategori;birim;kritik_esik;emniyet_stogu;baslangic_stogu
A1;111;Çelik Vida;Hırdavat;kutu;10;2,5;12,5
A2;;=cmd|'/c calc'!A0;;;;;
A3;111;Tekrar;;;;;
A1;;Tekrar;;;;;
A4;;;;;;;
A5;;Bozuk;;;-1;1.000;x
"""


async def test_product_import_reports_and_applies(client: AsyncClient) -> None:
    admin = await register(client)
    preview = (await upload(client, admin, "products", PRODUCTS, dry_run=True)).json()
    assert await get(client, admin, "/products") == []
    assert await get(client, admin, "/imports") == []

    report = (await upload(client, admin, "products", PRODUCTS)).json()
    assert report.pop("import_id") and preview.pop("import_id") is None
    assert (preview.pop("dry_run"), report.pop("dry_run")) == (True, False)
    assert report == preview
    assert (report["total_rows"], report["created_count"], report["error_count"]) == (6, 2, 4)
    assert [(e["line"], e["column"]) for e in report["errors"]] == [
        (4, "barkod"),
        (5, "sku"),
        (6, "ad"),
        (7, "baslangic_stogu"),
        (7, "emniyet_stogu"),
        (7, "kritik_esik"),
    ]
    assert [(w["line"], w["column"]) for w in report["warnings"]] == [(3, "ad")]

    first, second = await get(client, admin, "/products")
    assert (first["name"], first["unit"], first["current_stock"]) == (
        "Çelik Vida",
        "kutu",
        "12.500",
    )
    assert (second["name"], second["unit"]) == ("cmd|'/c calc'!A0", "adet")
    (movement,) = await get(client, admin, f"/products/{first['id']}/movements")
    assert (movement["movement_type"], movement["quantity"]) == ("GİRİŞ", "12.500")
    logs = await get(client, admin, f"/audit-logs?entity_id={first['id']}")
    assert {log["action"] for log in logs} == {"product.create", "stock.movement"}
    assert logs[0]["ip_address"] == "127.0.0.1"
    (history,) = await get(client, admin, "/imports")
    assert (history["file_name"], history["created_count"]) == ("dosya.csv", 2)


async def test_existing_products_are_updated_without_touching_stock(client: AsyncClient) -> None:
    admin = await register(client)
    first = await create_product(client, admin, sku="A1", name="Eski", category="Kat")
    await create_product(client, admin, sku="A2", name="Aynı", barcode="222")
    await move(client, admin, first, "GİRİŞ", 7)
    content = "sku;ad;kategori;barkod;baslangic_stogu\nA1;Yeni;;;99\nA2;Aynı;;;\nA3;Çakışan;;222;\n"
    report = (await upload(client, admin, "products", content)).json()
    counts = [report[f"{name}_count"] for name in ("created", "updated", "unchanged", "error")]
    assert counts == [0, 1, 1, 1]
    assert (report["errors"][0]["line"], report["errors"][0]["column"]) == (4, "barkod")
    assert "yok sayıldı" in report["warnings"][0]["message"]

    product = (await client.get(f"/products/{first}", headers=admin.headers)).json()
    assert (product["name"], product["category"]) == ("Yeni", "Kat")
    assert product["current_stock"] == "7.000"
    (log,) = await get(client, admin, "/audit-logs?action=product.update")
    assert (log["old_value"], log["new_value"]) == ({"name": "Eski"}, {"name": "Yeni"})


async def test_sales_import(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    product_id = await create_product(client, admin, sku="A1")
    await create_product(client, other, sku="BASKA")
    await move(client, admin, product_id, "GİRİŞ", 5)
    content = (
        "SKU;Satış Tarihi;Miktar;Birim Fiyat\n"
        "A1;31.12.2025;3;12,50\nA1;2025-12-30;1;\nBASKA;31.12.2025;1;1\nA1;yarın;0;1,234\n"
    )
    report = (await upload(client, admin, "sales", content)).json()
    assert (report["created_count"], report["error_count"]) == (2, 2)
    assert [(e["line"], e["column"]) for e in report["errors"]] == [
        (4, "sku"),
        (5, "birim_fiyat"),
        (5, "miktar"),
        (5, "satis_tarihi"),
    ]
    product = (await client.get(f"/products/{product_id}", headers=admin.headers)).json()
    assert product["current_stock"] == "5.000"
    for dry_run in (True, False):
        repeated = await upload(client, admin, "sales", content, dry_run=dry_run)
        assert repeated.status_code == 409


async def test_sales_file_can_be_retried_if_nothing_was_imported(client: AsyncClient) -> None:
    admin = await register(client)
    content = "sku;satis_tarihi;miktar\nA1;31.12.2025;3\n"
    assert (await upload(client, admin, "sales", content)).json()["created_count"] == 0
    await create_product(client, admin, sku="A1")
    assert (await upload(client, admin, "sales", content)).json()["created_count"] == 1


async def test_excel_and_encodings(client: AsyncClient) -> None:
    admin = await register(client)
    book = xlsx([["SKU", "Ad", "Barkod", "Başlangıç Stoğu"], ["E1", "Işık", 8690000000001, 2.5]])
    assert (await upload(client, admin, "products", book)).json()["created_count"] == 1
    turkish = "sku;ad\nE2;Şişe ĞÜÖÇİı\n".encode("cp1254")
    assert (await upload(client, admin, "products", turkish)).json()["created_count"] == 1
    comma = b"\xef\xbb\xbf" + 'sku,ad\nE3,"Virgül, ""tırnak"""\n'.encode()
    assert (await upload(client, admin, "products", comma)).json()["created_count"] == 1
    products = await get(client, admin, "/products")
    assert [p["name"] for p in products] == ["Işık", "Şişe ĞÜÖÇİı", 'Virgül, "tırnak"']
    assert (products[0]["barcode"], products[0]["current_stock"]) == ("8690000000001", "2.500")


@pytest.mark.parametrize("kind", ["products", "sales"])
@pytest.mark.parametrize("file_type", ["csv", "xlsx"])
async def test_template_can_be_imported(client: AsyncClient, kind: str, file_type: str) -> None:
    admin = await register(client)
    if kind == "sales":
        await create_product(client, admin, sku="KLM-001")
    url = f"/imports/templates/{kind}.{file_type}"
    template = await client.get(url, headers=admin.headers)
    assert template.status_code == 200
    report = (await upload(client, admin, kind, template.content)).json()
    assert (report["created_count"], report["error_count"]) == (1, 0), report


async def test_permissions_are_checked_before_reading_the_file(client: AsyncClient) -> None:
    admin = await register(client)
    analyst = await add_user(client, admin, "Analist")
    editor = await add_user(client, admin, "Depo_Sorumlusu")

    async def endless() -> AsyncIterator[bytes]:
        raise AssertionError("dosya okunmamalıydı")
        yield b""

    kind = {"Content-Type": "multipart/form-data; boundary=x"}
    for headers, expected in (({}, 401), (analyst.headers, 403)):
        response = await client.post("/imports/products", headers=headers | kind, content=endless())
        assert response.status_code == expected
    assert (await client.get("/imports", headers=analyst.headers)).status_code == 403
    assert (await upload(client, editor, "products", "sku;ad\nA;B\n")).status_code == 200


async def test_sixth_import_in_a_minute_is_limited(client: AsyncClient) -> None:
    admin = await register(client)
    statuses = [
        (await upload(client, admin, "products", "sku;ad\nA;B\n")).status_code for _ in range(6)
    ]
    assert statuses == [200] * 5 + [429]


async def test_parallel_imports_never_duplicate(client: AsyncClient) -> None:
    admin = await register(client)
    await create_product(client, admin, sku="A1")
    content = "sku;satis_tarihi;miktar\n" + "A1;31.12.2025;1\n" * 3000
    responses = await asyncio.gather(*(upload(client, admin, "sales", content) for _ in range(4)))
    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409]


async def test_missing_file_field(client: AsyncClient) -> None:
    admin = await register(client)
    response = await client.post(
        "/imports/products", headers=admin.headers, files={"baska": ("x.csv", b"sku;ad\nA;B\n")}
    )
    assert response.status_code == 422
