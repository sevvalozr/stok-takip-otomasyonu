from enum import StrEnum
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, TenantMixin, text_enum


class ImportKind(StrEnum):
    PRODUCTS = "products"
    SALES = "sales"


class DataImport(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Tamamlanmış toplu aktarım; önizlemeler kaydedilmez."""

    __tablename__ = "data_imports"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"]),
        Index(None, "tenant_id", "created_at"),
        # Aynı satış dosyası iki kez sayılmaz; hiç satır aktarmayan deneme engel olmaz
        Index(
            None,
            "tenant_id",
            "file_hash",
            unique=True,
            postgresql_where=text("kind = 'sales' AND created_count > 0"),
        ),
    )

    user_id: Mapped[UUID]
    kind: Mapped[ImportKind] = mapped_column(text_enum(ImportKind, "kind"))
    file_name: Mapped[str] = mapped_column(String(255))
    file_hash: Mapped[str] = mapped_column(String(64))
    total_rows: Mapped[int]
    created_count: Mapped[int]
    updated_count: Mapped[int]
    error_count: Mapped[int]
