from datetime import date
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, Quantity, TenantMixin


class Forecast(IdMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "product_id"], ["products.tenant_id", "products.id"]),
        # Tarih aralığı sorgularının indeksi de budur (ilk üç sütun)
        UniqueConstraint("tenant_id", "product_id", "forecast_date", "model_version"),
        CheckConstraint(
            "lower_bound <= expected_demand AND expected_demand <= upper_bound",
            name="bounds_order",
        ),
    )

    product_id: Mapped[UUID]
    forecast_date: Mapped[date]
    lower_bound: Mapped[Quantity]
    expected_demand: Mapped[Quantity]
    upper_bound: Mapped[Quantity]
    model_version: Mapped[str] = mapped_column(String(100))
