from datetime import date
from decimal import Decimal
from enum import IntEnum
from uuid import UUID

from pydantic import BaseModel

from app.schemas.base import StrictRequest


class Period(IntEnum):
    WEEK = 7
    MONTH = 30
    QUARTER = 90


class PeriodQuery(StrictRequest):
    days: Period = Period.MONTH


class SalesTotals(BaseModel):
    """Ciro yalnızca birim fiyatı girilmiş satışları içerir."""

    quantity: Decimal
    revenue: Decimal
    unpriced_sales_count: int


class DashboardSummary(BaseModel):
    date_from: date
    date_to: date
    product_count: int
    low_stock_count: int
    out_of_stock_count: int
    current: SalesTotals
    previous: SalesTotals
    last_sale_date: date | None


class CategorySummary(BaseModel):
    category: str | None
    product_count: int
    low_stock_count: int


class CategoryList(BaseModel):
    items: list[CategorySummary]


class TopProduct(BaseModel):
    product_id: UUID
    sku: str
    name: str
    unit: str
    quantity: Decimal
    revenue: Decimal


class TopProductList(BaseModel):
    date_from: date
    date_to: date
    items: list[TopProduct]
