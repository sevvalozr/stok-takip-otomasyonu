from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    Base,
    CreatedAtMixin,
    IdMixin,
    Quantity,
    TenantMixin,
    UpdatedAtMixin,
)

NOT_DELETED = text("deleted_at IS NULL")


class Product(IdMixin, TenantMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        # Diğer tabloların (tenant_id, product_id) yabancı anahtarlarının hedefi
        UniqueConstraint("tenant_id", "id"),
        # Silinmiş (soft delete) ürünün SKU ve barkodu yeniden kullanılabilir
        Index(None, "tenant_id", "sku", unique=True, postgresql_where=NOT_DELETED),
        Index(None, "tenant_id", "barcode", unique=True, postgresql_where=NOT_DELETED),
        Index(
            None,
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
            postgresql_where=NOT_DELETED,
        ),
        CheckConstraint("current_stock >= 0", name="current_stock_non_negative"),
        CheckConstraint("min_stock_threshold >= 0", name="min_stock_threshold_non_negative"),
        CheckConstraint("safety_stock >= 0", name="safety_stock_non_negative"),
        CheckConstraint("lead_time_days BETWEEN 0 AND 365", name="lead_time_range"),
        CheckConstraint("unit_cost > 0", name="unit_cost_positive"),
    )

    sku: Mapped[str] = mapped_column(String(64))
    barcode: Mapped[str | None] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(20), server_default="adet")
    current_stock: Mapped[Quantity] = mapped_column(server_default="0")
    min_stock_threshold: Mapped[Quantity] = mapped_column(server_default="0")
    safety_stock: Mapped[Quantity] = mapped_column(server_default="0")
    # Boşsa firmanın varsayılanı (reorder_settings) kullanılır
    lead_time_days: Mapped[int | None]
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    deleted_at: Mapped[datetime | None]
    # Aramada kullanılır; sorguyu search_product_ids fonksiyonu yapar
    search_text: Mapped[str] = mapped_column(
        Text,
        Computed(
            "normalize_search(name || chr(10) || sku || chr(10) || COALESCE(barcode, ''))",
            persisted=True,
        ),
        deferred=True,
    )
