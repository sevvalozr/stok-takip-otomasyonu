import io
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.cell import Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.worksheet import Worksheet

from app.purchase_orders.document import HEADERS, INCOMPLETE, SYMBOLS, TITLE, PurchaseOrder

_WIDTHS = (6, 20, 42, 12, 10, 18, 20)
_HEADER_ROW = 7
_MONEY = "#,##0.00"


def _write(sheet: Worksheet, row: int, column: int, value: str | int | Decimal | None) -> Cell:
    cell = sheet.cell(row, column)
    assert isinstance(cell, Cell)
    cell.value = value
    if isinstance(value, str):
        # "=" ile başlayan ürün adı formül olarak çalışmaz, metin kalır
        cell.data_type = "s"
        cell.quotePrefix = value[:1] in "=+-@"
    return cell


def build_xlsx(order: PurchaseOrder) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert isinstance(sheet, Worksheet)
    sheet.title = "Sipariş"
    _write(sheet, 1, 1, order.company).font = Font(bold=True, size=12)
    _write(sheet, 2, 1, TITLE).font = Font(bold=True, size=16)
    details = (
        ("Form no", order.number),
        ("Tarih", f"{order.created_at:%d.%m.%Y}"),
        ("Tedarikçi", order.supplier),
    )
    for row, (label, text) in enumerate(details, start=3):
        _write(sheet, row, 1, label)
        _write(sheet, row, 3, text)

    for column, (header, width) in enumerate(zip(HEADERS, _WIDTHS, strict=True), start=1):
        cell = _write(sheet, _HEADER_ROW, column, header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0F5252")
        cell.alignment = Alignment(horizontal="right" if column in (1, 4, 6, 7) else "left")
        sheet.column_dimensions[cell.column_letter].width = width
    row = _HEADER_ROW
    for number, line in enumerate(order.lines, start=1):
        row += 1
        values = (number, line.sku, line.name, line.quantity, line.unit, line.unit_cost, line.total)
        for column, value in enumerate(values, start=1):
            _write(sheet, row, column, value)
        sheet.cell(row, 4).number_format = "#,##0.###"
        sheet.cell(row, 6).number_format = sheet.cell(row, 7).number_format = _MONEY
        sheet.cell(row, 3).alignment = Alignment(wrap_text=True, vertical="top")
    row += 1
    if order.total is not None:
        _write(sheet, row, 6, f"Toplam ({SYMBOLS[order.currency]})").font = Font(bold=True)
        total = _write(sheet, row, 7, order.total)
        total.font, total.number_format = Font(bold=True), _MONEY
    if not order.is_complete:
        row += 1
        _write(sheet, row, 1, INCOMPLETE)
    if order.note:
        _write(sheet, row + 2, 1, f"Not: {order.note}")
    _write(sheet, row + 5, 1, "Hazırlayan:")
    _write(sheet, row + 5, 4, "Onaylayan:")
    sheet.freeze_panes = f"A{_HEADER_ROW + 1}"
    sheet.print_title_rows = f"{_HEADER_ROW}:{_HEADER_ROW}"
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
