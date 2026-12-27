from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, LargeBinary, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, Quantity, TenantMixin


class ForecastTotal(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Ürünün 7, 30 ve 90 günlük toplam talebi; ürün başına yalnızca son tahmin tutulur."""

    __tablename__ = "forecast_totals"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "product_id"], ["products.tenant_id", "products.id"]),
        UniqueConstraint("tenant_id", "product_id"),
        *(
            CheckConstraint(
                f"lower_{days} <= expected_{days} AND expected_{days} <= upper_{days}",
                name=f"bounds_order_{days}",
            )
            for days in (7, 30, 90)
        ),
    )

    product_id: Mapped[UUID]
    start_date: Mapped[date]
    lower_7: Mapped[Quantity]
    expected_7: Mapped[Quantity]
    upper_7: Mapped[Quantity]
    lower_30: Mapped[Quantity]
    expected_30: Mapped[Quantity]
    upper_30: Mapped[Quantity]
    lower_90: Mapped[Quantity]
    expected_90: Mapped[Quantity]
    upper_90: Mapped[Quantity]
    method: Mapped[str] = mapped_column(String(30))
    low_confidence: Mapped[bool]
    # Modelin görmediği son dönemdeki hata; geçmiş yetersizse boştur
    rmse: Mapped[float | None]
    wape: Mapped[float | None]
    mape: Mapped[float | None]
    accuracy_30: Mapped[float | None]
    model_version: Mapped[str] = mapped_column(String(100))


class ForecastModel(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Bir tahmin çalışması ve o çalışmada eğitilen LightGBM modeli."""

    __tablename__ = "forecast_models"
    __table_args__ = (UniqueConstraint("tenant_id", "version"),)

    version: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date]
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB)
    artifact: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
