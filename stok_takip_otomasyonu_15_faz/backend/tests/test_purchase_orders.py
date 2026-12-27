import io
import re
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from openpyxl import load_workbook
from pypdf import PdfReader

from tests.auth_helpers import Account, add_user, register
from tests.product_helpers import create_product

pytestmark = pytest.mark.anyio


async def export(
    client: AsyncClient, user: Account, lines: list[tuple[str, object]], **fields: object
) -> Response:
    body = {
        "format": "xlsx",
        "lines": [{"product_id": product, "quantity": quantity} for product, quantity in lines],
    } | fields
    return await client.post("/purchase-orders/export", headers=user.headers, json=body)


def cells(response: Response) -> list[list[object]]:
    assert response.status_code == 200, response.text
    sheet = load_workbook(io.BytesIO(response.content)).active
    assert sheet is not None
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def pdf_text(response: Response) -> str:
    assert response.status_code == 200, response.text
    pages = PdfReader(io.BytesIO(response.content)).pages
    return re.sub(r"\s+", " ", " ".join(page.extract_text() for page in pages))


async def test_both_formats_carry_the_same_order(client: AsyncClient) -> None:
    admin = await register(client)
    settings = {"currency": "EUR"}
    changed = await client.put("/recommendations/settings", headers=admin.headers, json=settings)
    assert changed.json()["currency"] == "EUR"
    name = "Çığ Şüpheli Öğütücü İĞNE"
    priced = await create_product(client, admin, sku="A-1", name=name, unit="kg", unit_cost="12.35")
    free = await create_product(client, admin, sku="B-2", name="Maliyetsiz")
    lines = [(priced, "1000.5"), (free, 3)]
    extra = {"supplier": "Yılmaz Kırtasiye", "note": "Acil\nteslim"}

    excel = await export(client, admin, lines, **extra)
    assert re.search(r'filename="SF-\d{8}-\d{6}\.xlsx"', excel.headers["content-disposition"])
    rows = cells(excel)
    assert [1, "A-1", name, 1000.5, "kg", 12.35, 12356.18] in rows
    assert [2, "B-2", "Maliyetsiz", 3, "adet", None, None] in rows
    assert any(row[5:] == ["Toplam (EUR)", 12356.18] for row in rows)
    assert rows[4][2] == "Yılmaz Kırtasiye"

    pdf = await export(client, admin, lines, format="pdf", **extra)
    assert pdf.headers["content-type"] == "application/pdf"
    text = pdf_text(pdf)
    for expected in (
        name,
        "1.000,5",
        "12.356,18 EUR",
        "Yılmaz Kırtasiye",
        "Acil teslim",
        "toplama dahil değildir",
    ):
        assert expected in text, expected


async def test_full_order_has_no_missing_cost_warning(client: AsyncClient) -> None:
    admin = await register(client)
    product = await create_product(client, admin, sku="A", unit_cost=2)
    text = pdf_text(await export(client, admin, [(product, 5)], format="pdf"))
    assert "Toplam: 10,00 TL" in text and "dahil değildir" not in text


async def test_long_order_repeats_header_on_every_page(client: AsyncClient) -> None:
    admin = await register(client)
    products = [
        await create_product(client, admin, sku=f"U-{i:03}", name="Uzun ürün adı " * 12)
        for i in range(40)
    ]
    response = await export(client, admin, [(p, 1) for p in products], format="pdf")
    pages = PdfReader(io.BytesIO(response.content)).pages
    assert len(pages) > 1
    texts = [page.extract_text() for page in pages]
    assert all(f"U-{i:03}" in "".join(texts) for i in range(40))
    assert all("SKU" in text for text in texts if "U-0" in text)


async def test_formula_like_names_stay_text(client: AsyncClient) -> None:
    admin = await register(client)
    formula = '=HYPERLINK("http://x","y")'
    product = await create_product(client, admin, sku="F", name=formula)
    response = await export(client, admin, [(product, 1)], supplier="=1+1", note="=2+2")
    sheet = load_workbook(io.BytesIO(response.content)).active
    assert sheet is not None
    values = [cell for row in sheet.iter_rows() for cell in row if cell.value is not None]
    assert formula in [cell.value for cell in values]
    assert all(cell.data_type != "f" for cell in values)


async def test_permissions_isolation_and_validation(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    editor = await add_user(client, admin, "Depo_Sorumlusu")
    analyst = await add_user(client, admin, "Analist")
    mine, foreign = await create_product(client, admin), await create_product(client, other)

    assert (await export(client, editor, [(mine, 1)])).status_code == 200
    assert (await export(client, analyst, [(mine, 1)])).status_code == 403
    assert (await export(client, admin, [(mine, 1), (foreign, 1)])).status_code == 404
    assert (await client.delete(f"/products/{mine}", headers=admin.headers)).status_code == 204
    assert (await export(client, admin, [(mine, 1)])).status_code == 404

    invalid: list[list[tuple[str, object]]] = [
        [],
        [(foreign, 0)],
        [(foreign, "1.2345")],
        [(foreign, 1), (foreign, 2)],
        [(str(uuid4()), 1) for _ in range(201)],
    ]
    for lines in invalid:
        assert (await export(client, admin, lines)).status_code == 422, lines[:2]
