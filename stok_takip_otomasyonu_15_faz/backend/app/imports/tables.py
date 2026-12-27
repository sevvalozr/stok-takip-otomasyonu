import re
from collections.abc import Callable, Generator, Iterator
from contextlib import closing
from dataclasses import dataclass
from typing import BinaryIO

from app.imports.cells import CellError, is_empty, parse_date, parse_number, parse_text
from app.imports.files import FileType, ImportFileError
from app.imports.readers import Row, read_rows
from app.imports.report import ImportReport, Issue
from app.models import ImportKind

CHUNK_SIZE = 5000
Record = tuple[object, ...]
# (değer, uyarı) döndürür
Parser = Callable[[object], tuple[object, str | None]]

_FOLD = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")


@dataclass(frozen=True)
class Column:
    header: str
    field: str
    parser: Parser
    example: str
    required: bool = False
    unique: bool = False


def _text(max_length: int) -> Parser:
    def parse(value: object) -> tuple[object, str | None]:
        text, cleaned = parse_text(value, max_length)
        return text, "Baştaki formül karakteri temizlendi" if cleaned else None

    return parse


def _number(places: int, *, allow_zero: bool = True, maximum: int | None = None) -> Parser:
    def parse(value: object) -> tuple[object, str | None]:
        number = parse_number(value, places, allow_zero=allow_zero)
        if maximum is not None and number > maximum:
            raise CellError(f"En fazla {maximum} olabilir")
        return number, None

    return parse


COLUMNS: dict[ImportKind, tuple[Column, ...]] = {
    ImportKind.PRODUCTS: (
        Column("sku", "sku", _text(64), "KLM-001", required=True, unique=True),
        Column("barkod", "barcode", _text(64), "8690000000001", unique=True),
        # Yalnızca yeni ürünlerde zorunlu; bu, veritabanında denetlenir
        Column("ad", "name", _text(255), "Mavi Kalem"),
        Column("kategori", "category", _text(120), "Kırtasiye"),
        Column("birim", "unit", _text(20), "adet"),
        Column("kritik_esik", "min_stock_threshold", _number(3), "20"),
        Column("emniyet_stogu", "safety_stock", _number(3), "5"),
        Column("teslim_suresi", "lead_time_days", _number(0, maximum=365), "7"),
        Column("birim_maliyet", "unit_cost", _number(2, allow_zero=False), "8,50"),
        Column("baslangic_stogu", "initial_stock", _number(3), "100"),
    ),
    ImportKind.SALES: (
        Column("sku", "sku", _text(64), "KLM-001", required=True),
        Column(
            "satis_tarihi",
            "sale_date",
            lambda value: (parse_date(value), None),
            "31.12.2025",
            required=True,
        ),
        Column("miktar", "quantity", _number(3, allow_zero=False), "3", required=True),
        Column("birim_fiyat", "unit_price", _number(2), "12,50"),
    ),
}


def _normalize_header(value: object) -> str:
    text = str(value or "").strip().translate(_FOLD).lower()
    return re.sub(r"[\s_-]+", "_", text)


def _match_header(values: tuple[object, ...], columns: tuple[Column, ...]) -> list[int | None]:
    """Her sütunun dosyadaki sırasını bulur; dosyada olmayan isteğe bağlı sütun None olur."""
    headers = [_normalize_header(value) for value in values]
    while headers and not headers[-1]:
        headers.pop()
    known = [column.header for column in columns]
    unknown = [header or "(boş)" for header in headers if header not in known]
    if unknown:
        names = ", ".join(name[:40] for name in unknown[:5])
        raise ImportFileError(f"Tanınmayan sütun: {names}. Geçerli sütunlar: {', '.join(known)}")
    if len(set(headers)) != len(headers):
        raise ImportFileError("Aynı sütun birden fazla kez var.")
    missing = [c.header for c in columns if c.required and c.header not in headers]
    if missing:
        raise ImportFileError(f"Zorunlu sütun eksik: {', '.join(missing)}")
    return [headers.index(name) if name in headers else None for name in known]


def _parse_rows(
    rows: Iterator[Row], kind: ImportKind, report: ImportReport
) -> Generator[list[Record]]:
    columns = COLUMNS[kind]
    first = next(rows, None)
    if first is None:
        raise ImportFileError("Dosya boş.")
    positions = _match_header(first[1], columns)
    seen: dict[str, dict[object, int]] = {c.header: {} for c in columns if c.unique}
    chunk: list[Record] = []

    for line, values in rows:
        report.total_rows += 1
        parsed: list[object] = []
        errors: list[Issue] = []
        warnings: list[Issue] = []
        if any(not is_empty(value) for value in values[len(first[1]) :]):
            errors.append(Issue(line, "", "Satırda başlıktan fazla hücre var"))
        for column, position in zip(columns, positions, strict=True):
            raw = values[position] if position is not None and position < len(values) else None
            if is_empty(raw):
                parsed.append(None)
                if column.required:
                    errors.append(Issue(line, column.header, "Boş olamaz"))
                continue
            try:
                value, warning = column.parser(raw)
            except CellError as error:
                errors.append(Issue(line, column.header, str(error)))
                continue
            parsed.append(value)
            if warning:
                warnings.append(Issue(line, column.header, warning))
            if column.unique and value in seen[column.header]:
                first_line = seen[column.header][value]
                message = f"Dosyada tekrar ediyor (ilk satır {first_line})"
                errors.append(Issue(line, column.header, message))

        if errors:
            report.add_row_errors(errors)
            continue
        report.add_warnings(warnings)
        for column, value in zip(columns, parsed, strict=True):
            if column.unique and value is not None:
                seen[column.header][value] = line
        chunk.append((line, *parsed))
        if len(chunk) == CHUNK_SIZE:
            yield chunk
            chunk = []
    if chunk:
        yield chunk


def parse_chunks(
    file: BinaryIO, file_type: FileType, kind: ImportKind, report: ImportReport
) -> Generator[list[Record]]:
    """Geçerli satırları (satır no, alanlar...) parçalar halinde üretir, hataları rapora yazar."""
    with closing(read_rows(file, file_type)) as rows:
        yield from _parse_rows(rows, kind, report)
