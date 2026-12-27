from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, Quantity, TenantMixin, text_enum


class MovementType(StrEnum):
    GIRIS = "GİRİŞ"
    CIKIS = "ÇIKIŞ"
    IADE = "İADE"
    SAYIM_FARKI = "SAYIM_FARKI"


class StockMovement(IdMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "product_id"], ["products.tenant_id", "products.id"]),
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"]),
        Index(None, "tenant_id", "product_id", "created_at"),
        # Yönü hareket türü belirler; yalnızca sayım farkı negatif olabilir
        CheckConstraint(
            "quantity > 0 OR (movement_type = 'SAYIM_FARKI' AND quantity <> 0)",
            name="quantity_sign",
        ),
    )

    product_id: Mapped[UUID]
    user_id: Mapped[UUID | None]
    movement_type: Mapped[MovementType] = mapped_column(text_enum(MovementType, "movement_type"))
    quantity: Mapped[Quantity]
    note: Mapped[str | None] = mapped_column(String(500))
