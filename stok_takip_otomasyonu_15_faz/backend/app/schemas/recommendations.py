from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import Currency
from app.schemas.base import StrictRequest


class QuantityMethod(StrEnum):
    EOQ = "eoq"
    THIRTY_DAYS = "thirty_days"


class ReorderSettingsBody(StrictRequest):
    model_config = ConfigDict(from_attributes=True)

    lead_time_days: int = Field(default=7, ge=0, le=365)
    order_cost: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = Field(
        default=None, description="Bir sipariş vermenin sabit maliyeti"
    )
    holding_rate: Decimal = Field(
        default=Decimal("0.2"),
        gt=0,
        le=5,
        decimal_places=4,
        description="Yıllık elde tutma maliyetinin birim maliyete oranı; 0.2 = %20",
    )
    currency: Currency = Field(
        default=Currency.TRY, description="Tüm maliyetlerin birimi; değiştirmek tutarları çevirmez"
    )


class RecommendationResponse(BaseModel):
    """Hesap değerleri sipariş günü içindir."""

    product_id: UUID
    sku: str
    name: str
    unit: str
    order_date: date = Field(description="Bugünse sipariş gecikmeden verilmelidir")
    quantity: Decimal
    quantity_method: QuantityMethod
    current_stock: Decimal
    stock_at_order: Decimal = Field(description="Sipariş günü elde kalması beklenen stok")
    stockout_date: date | None = Field(description="Sipariş verilmezse stoğun biteceği gün")
    lead_time_days: int
    lead_time_is_default: bool
    lead_time_demand: Decimal
    safety_stock: Decimal
    safety_stock_is_calculated: bool
    reorder_point: Decimal
    forecast_start_date: date
    forecast_is_stale: bool
    low_confidence: bool


class PlannedOrder(BaseModel):
    order_date: date
    quantity: Decimal


class ReorderInputsResponse(BaseModel):
    """Arayüzdeki senaryo hesabının girdileri; öneri listesiyle aynı değerler."""

    today: date
    forecast_start_date: date
    forecast_is_stale: bool
    current_stock: Decimal
    lead_time_days: int
    lead_time_is_default: bool
    safety_stock: float = Field(description="Hesapta kullanılan, yuvarlanmamış değer")
    safety_stock_is_calculated: bool
    stockout_date: date | None = Field(description="Sipariş verilmezse stoğun biteceği gün")
    order: PlannedOrder | None = Field(description="Boşsa 90 gün içinde sipariş gerekmez")
