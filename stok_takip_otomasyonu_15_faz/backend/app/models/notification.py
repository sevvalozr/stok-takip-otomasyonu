from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, TenantMixin, text_enum


class NotificationType(StrEnum):
    LOW_STOCK = "low_stock"
    FORECAST_COMPLETED = "forecast_completed"
    FORECAST_FAILED = "forecast_failed"


class Notification(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Firmaya ait bildirim; bir kişi okuyunca herkes için okunmuş sayılır."""

    __tablename__ = "notifications"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "product_id"], ["products.tenant_id", "products.id"]),
        ForeignKeyConstraint(["tenant_id", "read_by"], ["users.tenant_id", "users.id"]),
        Index(None, "tenant_id", "created_at"),
    )

    type: Mapped[NotificationType] = mapped_column(text_enum(NotificationType, "type"))
    product_id: Mapped[UUID | None]
    is_urgent: Mapped[bool]
    # Uyarı anındaki değerler; ürün sonradan değişse de bildirim aynı kalır
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    read_at: Mapped[datetime | None]
    read_by: Mapped[UUID | None]
