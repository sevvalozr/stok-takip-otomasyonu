from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.pagination import CursorQuery
from app.schemas.base import StrictRequest

Amount = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=3)]
LeadTime = Annotated[int, Field(ge=0, le=365)]
Cost = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Code = Annotated[str, Field(min_length=1, max_length=64)]
Name = Annotated[str, Field(min_length=1, max_length=255)]
Category = Annotated[str, Field(min_length=1, max_length=120)]
Unit = Annotated[str, Field(min_length=1, max_length=20)]


class ProductCreateRequest(StrictRequest):
    sku: Code
    barcode: Code | None = None
    name: Name
    category: Category | None = None
    unit: Unit = "adet"
    min_stock_threshold: Amount = Decimal(0)
    safety_stock: Amount = Decimal(0)
    lead_time_days: LeadTime | None = None
    unit_cost: Cost | None = None


class ProductUpdateRequest(StrictRequest):
    """Yalnızca gönderilen alanlar değişir; stok miktarı stok hareketiyle değişir."""

    sku: Code | None = None
    barcode: Code | None = None
    name: Name | None = None
    category: Category | None = None
    unit: Unit | None = None
    min_stock_threshold: Amount | None = None
    safety_stock: Amount | None = None
    lead_time_days: LeadTime | None = None
    unit_cost: Cost | None = None

    @model_validator(mode="after")
    def reject_null_for_required(self) -> Self:
        for field in self.model_fields_set - {"barcode", "category", "lead_time_days", "unit_cost"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} boş olamaz")
        return self


class ProductQuery(CursorQuery):
    # Ekran 10.000 ürünü dakikadaki istek sınırına takılmadan gezebilmelidir
    limit: int = Field(default=50, ge=1, le=500)
    q: str | None = Field(default=None, min_length=2, max_length=100)
    category: Category | None = None
    low_stock: bool = Field(default=False, description="Yalnızca kritik eşiğin altındakiler")

    @model_validator(mode="after")
    def reject_combined_filters(self) -> Self:
        if self.q is not None and self.low_stock:
            raise ValueError("Arama ve kritik stok filtresi birlikte kullanılamaz")
        return self


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku: str
    barcode: str | None
    name: str
    category: str | None
    unit: str
    current_stock: Decimal
    min_stock_threshold: Decimal
    safety_stock: Decimal
    lead_time_days: int | None
    unit_cost: Decimal | None
    created_at: datetime
    updated_at: datetime
