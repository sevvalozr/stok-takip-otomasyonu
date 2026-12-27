from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TenantMixin, UpdatedAtMixin, text_enum


class Currency(StrEnum):
    TRY = "TRY"
    USD = "USD"
    EUR = "EUR"


class ReorderSettings(IdMixin, TenantMixin, UpdatedAtMixin, Base):
    """Firmanın sipariş hesabı varsayılanları; satır yoksa sütun varsayılanları geçerlidir."""

    __tablename__ = "reorder_settings"
    __table_args__ = (
        UniqueConstraint("tenant_id"),
        CheckConstraint("lead_time_days BETWEEN 0 AND 365", name="lead_time_range"),
        CheckConstraint("order_cost > 0", name="order_cost_positive"),
        CheckConstraint("holding_rate > 0 AND holding_rate <= 5", name="holding_rate_range"),
    )

    lead_time_days: Mapped[int] = mapped_column(server_default="7")
    order_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # Bir birimi bir yıl elde tutmanın maliyeti / birim maliyet
    holding_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), server_default="0.2")
    # Tüm maliyetlerin birimi; değişince tutarlar çevrilmez
    currency: Mapped[Currency] = mapped_column(
        text_enum(Currency, "currency", length=3), server_default="TRY"
    )
