import io
import zipfile

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import register
from tests.import_helpers import get, upload, xlsx

pytestmark = pytest.mark.anyio


def archive(**files: bytes) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in {"[Content_Types].xml": b"", "xl/workbook.xml": b"", **files}.items():
            target.writestr(name, data)
    return output.getvalue()


def with_part(book: bytes, name: str, change: tuple[bytes, bytes]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(book)) as source, zipfile.ZipFile(output, "w") as target:
        for item in source.namelist():
            data = source.read(item)
            target.writestr(item, data.replace(*change) if item == name else data)
    return output.getvalue()


ENTITY_BOMB = with_part(
    xlsx([["sku", "ad"], ["A", "B"]]),
    "xl/worksheets/sheet1.xml",
    (b"<worksheet", b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><worksheet'),
)


SHEET = "xl/worksheets/sheet1.xml"
SMALL_BOOK = xlsx([["sku", "ad"], ["A", "B"]])
# Birkaç KB'lık dosya, milyarlarca boş satır veya çok geniş satır bildirerek işlemciyi tüketmemeli
FAR_ROW = with_part(SMALL_BOOK, SHEET, (b'<row r="2"', b'<row r="999999999"'))
FAR_COLUMN = with_part(SMALL_BOOK, SHEET, (b'r="B1"', b'r="XFD1"'))


def corrupt_compressed_sheet() -> bytes:
    with zipfile.ZipFile(io.BytesIO(SMALL_BOOK)) as source:
        info = source.getinfo(SHEET)
    data = bytearray(SMALL_BOOK)
    start = info.header_offset + 30 + len(SHEET)
    data[start : start + 40] = b"\xff" * 40
    return bytes(data)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (FAR_ROW, "satır"),
        (FAR_COLUMN, "sütun"),
        (corrupt_compressed_sheet(), "okunamadı"),
        (b"", "boş"),
        (b"%PDF-1.7 sahte", "Yalnızca"),
        (b"MZ\x90\x00\x03", "Yalnızca"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "Yalnızca"),
        (b"PK\x03\x04bozuk", "bozuk"),
        (archive(**{"xl/vbaProject.bin": b"x"}), "Makro"),
        (archive(**{"xl/worksheets/sheet1.xml": b"0" * (3 * 1024 * 1024)}), "çok büyük"),
        (archive(), "okunamadı"),
        (ENTITY_BOMB, "okunamadı"),
        (b"sku;ad;parola\nA;B;C\n", "parola"),
        (b"ad\nB\n", "sku"),
        (b"sku;sku\nA;B\n", "birden fazla"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_unsafe_or_invalid_files_are_rejected(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, content: bytes, message: str
) -> None:
    monkeypatch.setattr("app.imports.files.MAX_UNPACKED_BYTES", 2 * 1024 * 1024)
    admin = await register(client)
    response = await upload(client, admin, "products", content, name="masum.xlsx")
    assert (response.status_code, message in response.text) == (422, True), response.text
    assert await get(client, admin, "/imports") == []


async def test_size_limit_applies_only_to_imports(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.routers.imports.MAX_FILE_BYTES", 3 * 1024 * 1024)
    monkeypatch.setattr("app.middleware.body_limit.MAX_UPLOAD_BYTES", 4 * 1024 * 1024)
    admin = await register(client)
    header = b"sku;ad\nA;B\n"
    two_mb = await upload(client, admin, "products", header + b"\n" * (2 * 1024 * 1024))
    assert two_mb.status_code == 200
    for size in (3, 5):  # dosya sınırı ve gövde sınırı ayrı ayrı
        too_big = await upload(client, admin, "products", header + b"\n" * (size * 1024 * 1024))
        assert too_big.status_code == 413
    other = await client.post("/products", headers=admin.headers, content=b" " * (2 * 1024 * 1024))
    assert other.status_code == 413


async def test_row_limit(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.imports.readers.MAX_ROWS", 2)
    admin = await register(client)
    rows = "sku;ad\n1;A\n2;B\n"
    assert (await upload(client, admin, "products", rows + "3;C\n")).status_code == 422
    assert await get(client, admin, "/products") == []
    assert (await upload(client, admin, "products", rows)).json()["created_count"] == 2
