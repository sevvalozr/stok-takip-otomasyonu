from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from sqlalchemy import DateTime, Enum, ForeignKey, MetaData, Numeric, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

Quantity = Annotated[Decimal, mapped_column(Numeric(14, 3))]


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}
    # Sunucuda üretilen değerler async oturumda sonradan okunamaz; RETURNING ile alınır.
    __mapper_args__: dict[str, Any] = {"eager_defaults": True}


class IdMixin:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.uuidv7())


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class UpdatedAtMixin:
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class TenantMixin:
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))


def text_enum(enum: type[StrEnum], name: str, *, length: int = 32) -> Enum:
    """Enum değerlerini CHECK kısıtlı metin olarak saklar."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=length,
        values_callable=lambda members: [member.value for member in members],
    )
