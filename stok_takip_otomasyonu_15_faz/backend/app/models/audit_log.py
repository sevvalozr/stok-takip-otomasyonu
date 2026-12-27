from ipaddress import IPv4Address, IPv6Address
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, String
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, TenantMixin


class AuditLog(IdMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"]),
        # Toplu aktarımın binlerce kaydı aynı ana sahiptir; id olmadan sayfalama yavaşlar
        Index(None, "tenant_id", "created_at", "id"),
        Index(None, "tenant_id", "entity_id", "created_at"),
    )

    user_id: Mapped[UUID | None]
    ip_address: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET)
    action: Mapped[str] = mapped_column(String(50))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[UUID | None]
    old_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    new_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
