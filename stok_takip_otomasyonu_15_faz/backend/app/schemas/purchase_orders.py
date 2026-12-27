from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.base import StrictRequest
from app.schemas.products import Amount

MAX_LINES = 200


class OrderFormat(StrEnum):
    PDF = "pdf"
    XLSX = "xlsx"


class OrderLineRequest(StrictRequest):
    product_id: UUID
    quantity: Annotated[Amount, Field(gt=0)]


class PurchaseOrderRequest(StrictRequest):
    """Ürün adı ve maliyeti istekten alınmaz, veritabanından okunur."""

    format: OrderFormat
    lines: list[OrderLineRequest] = Field(min_length=1, max_length=MAX_LINES)
    supplier: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def unique_products(self) -> Self:
        if len({line.product_id for line in self.lines}) != len(self.lines):
            raise ValueError("Bir ürün formda yalnızca bir kez yer alabilir")
        return self

    def quantities(self) -> dict[UUID, Decimal]:
        return {line.product_id: line.quantity for line in self.lines}
