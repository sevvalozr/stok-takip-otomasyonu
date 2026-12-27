"""Satın alma formunun içeriği; PDF ve Excel aynı veriden üretilir."""

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.models import Currency

SYMBOLS = {Currency.TRY: "TL", Currency.USD: "USD", Currency.EUR: "EUR"}
HEADERS = ("No", "SKU", "Ürün", "Miktar", "Birim", "Birim maliyet", "Tutar")
TITLE = "Satın Alma Siparişi"
INCOMPLETE = "Maliyeti girilmemiş ürünler toplama dahil değildir."


@dataclass(frozen=True)
class OrderLine:
    sku: str
    name: str
    unit: str
    quantity: Decimal
    unit_cost: Decimal | None

    @property
    def total(self) -> Decimal | None:
        if self.unit_cost is None:
            return None
        return (self.quantity * self.unit_cost).quantize(Decimal("0.01"), ROUND_HALF_UP)


@dataclass(frozen=True)
class PurchaseOrder:
    company: str
    created_at: datetime
    currency: Currency
    supplier: str
    note: str
    lines: list[OrderLine]

    @property
    def number(self) -> str:
        return f"SF-{self.created_at:%Y%m%d-%H%M%S}"

    @property
    def total(self) -> Decimal | None:
        totals = [line.total for line in self.lines if line.total is not None]
        return sum(totals, Decimal(0)) if totals else None

    @property
    def is_complete(self) -> bool:
        return all(line.unit_cost is not None for line in self.lines)
