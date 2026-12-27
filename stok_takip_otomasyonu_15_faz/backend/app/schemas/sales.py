from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import CursorQuery
from app.schemas.base import StrictRequest
from app.schemas.products import Amount


class SaleRequest(StrictRequest):
    product_id: UUID
    quantity: Annotated[Amount, Field(gt=0)]
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=13, decimal_places=2)


class SalesQuery(CursorQuery):
    product_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = Field(default=None, description="Bu gün dahildir")


class SaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    sale_date: date
    quantity: Decimal
    unit_price: Decimal | None
    created_at: datetime


class SaleResult(BaseModel):
    current_stock: Decimal
    sale: SaleResponse
