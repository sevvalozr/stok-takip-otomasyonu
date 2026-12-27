from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import MovementType
from app.schemas.base import StrictRequest
from app.schemas.products import Amount


class MovementRequest(StrictRequest):
    movement_type: Literal[MovementType.GIRIS, MovementType.CIKIS, MovementType.IADE]
    quantity: Annotated[Amount, Field(gt=0)]
    note: str | None = Field(default=None, max_length=500)


class CountRequest(StrictRequest):
    """Sayım: rafta sayılan miktar gönderilir, farkı sistem hesaplar."""

    movement_type: Literal[MovementType.SAYIM_FARKI]
    counted_quantity: Amount
    note: str | None = Field(default=None, max_length=500)


AnyMovementRequest = Annotated[MovementRequest | CountRequest, Field(discriminator="movement_type")]


class MovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    movement_type: MovementType
    quantity: Decimal
    user_id: UUID | None
    note: str | None
    created_at: datetime


class MovementResult(BaseModel):
    """Sayımda fark yoksa hareket kaydedilmez ve `movement` boştur."""

    current_stock: Decimal
    movement: MovementResponse | None
