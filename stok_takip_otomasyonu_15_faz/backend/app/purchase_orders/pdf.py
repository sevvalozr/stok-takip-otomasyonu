from decimal import Decimal
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import TableCellFillMode, XPos, YPos
from fpdf.fonts import FontFace

from app.purchase_orders.document import HEADERS, INCOMPLETE, SYMBOLS, TITLE, PurchaseOrder

_FONTS = Path(__file__).parent / "fonts"
_FONT = "DejaVu"
_WIDTHS = (8, 30, 62, 20, 14, 26, 30)
_ALIGN = ("RIGHT", "LEFT", "LEFT", "RIGHT", "LEFT", "RIGHT", "RIGHT")
_TEAL, _LIGHT, _GRAY = (15, 82, 82), (240, 246, 246), (90, 90, 90)


def format_number(value: Decimal, places: int | None = None) -> str:
    """1234.5 -> 1.234,5 ; `places` boşsa gereksiz sıfırlar yazılmaz."""
    text = f"{value:,.3f}".rstrip("0").rstrip(".") if places is None else f"{value:,.{places}f}"
    return text.translate(str.maketrans(",.", ".,"))


class _Document(FPDF):
    def __init__(self, number: str) -> None:
        super().__init__(format="A4")
        self._number = number
        self.add_font(_FONT, fname=_FONTS / "DejaVuSans.ttf")
        self.add_font(_FONT, "B", _FONTS / "DejaVuSans-Bold.ttf")
        self.set_auto_page_break(True, margin=20)
        self.set_margin(10)
        self.add_page()

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font(_FONT, size=8)
        self.set_text_color(*_GRAY)
        self.cell(0, 6, f"{self._number}   Sayfa {self.page_no()}/{{nb}}", align="C")

    def line_of(self, text: str, height: float, *, size: float, bold: bool = False) -> None:
        self.set_font(_FONT, "B" if bold else "", size)
        self.multi_cell(0, height, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _table(pdf: _Document, order: PurchaseOrder) -> None:
    pdf.set_font(_FONT, size=8)
    pdf.set_draw_color(200, 210, 210)
    with pdf.table(
        col_widths=_WIDTHS,
        text_align=_ALIGN,
        line_height=5,
        padding=1,
        headings_style=FontFace(emphasis="BOLD", color=255, fill_color=_TEAL),
        cell_fill_color=_LIGHT,
        cell_fill_mode=TableCellFillMode.ROWS,
        borders_layout="HORIZONTAL_LINES",
    ) as table:
        table.row(HEADERS)
        for number, line in enumerate(order.lines, start=1):
            costs = (line.unit_cost, line.total)
            table.row(
                (
                    str(number),
                    line.sku,
                    line.name,
                    format_number(line.quantity),
                    line.unit,
                    *("" if cost is None else format_number(cost, 2) for cost in costs),
                )
            )


def build_pdf(order: PurchaseOrder) -> bytes:
    pdf = _Document(order.number)
    pdf.set_title(f"{TITLE} {order.number}")
    pdf.set_lang("tr")
    pdf.line_of(order.company, 7, size=12, bold=True)
    pdf.set_text_color(*_TEAL)
    pdf.line_of(TITLE, 11, size=18, bold=True)
    pdf.set_text_color(0)
    pdf.ln(2)
    pdf.line_of(f"Form no: {order.number}", 5.5, size=9)
    pdf.line_of(f"Tarih: {order.created_at:%d.%m.%Y}", 5.5, size=9)
    pdf.line_of(f"Tedarikçi: {order.supplier or '…' * 25}", 5.5, size=9)
    pdf.ln(4)
    _table(pdf, order)
    pdf.ln(3)
    if order.total is not None:
        amount = f"{format_number(order.total, 2)} {SYMBOLS[order.currency]}"
        pdf.set_font(_FONT, "B", 11)
        pdf.cell(0, 7, f"Toplam: {amount}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if not order.is_complete:
        pdf.line_of(INCOMPLETE, 5, size=8)
    if order.note:
        pdf.ln(2)
        pdf.line_of("Not", 5.5, size=9, bold=True)
        pdf.line_of(order.note, 5, size=9)
    with pdf.unbreakable() as signatures:
        signatures.ln(14)
        signatures.set_font(_FONT, size=9)
        for label in ("Hazırlayan", "Onaylayan"):
            signatures.cell(95, 6, f"{label}: {'…' * 18}")
        signatures.ln()
    return bytes(pdf.output())
