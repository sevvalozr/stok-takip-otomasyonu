from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, Quantity, TenantMixin


class SalesHistory(IdMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "sales_history"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "product_id"], ["products.tenant_id", "products.id"]),
        Index(None, "tenant_id", "product_id", "sale_date"),
        Index(None, "tenant_id", "sale_date", "id"),
        CheckConstraint("quantity >= 0", name="quantity_non_negative"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
    )

    product_id: Mapped[UUID]
    sale_date: Mapped[date]
    quantity: Mapped[Quantity]
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
