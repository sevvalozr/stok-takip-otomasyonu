from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from pydantic_core import to_jsonable_python
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.client_ip import IpAddress
from app.core.pagination import fetch_page
from app.database import tenant_session
from app.models import AuditLog
from app.schemas.audit_logs import AuditLogQuery


class AuditAction(StrEnum):
    TENANT_REGISTER = "tenant.register"
    USER_CREATE = "user.create"
    LOGIN = "auth.login"
    LOGIN_FAILED = "auth.login_failed"
    LOGOUT = "auth.logout"
    PASSWORD_RESET = "auth.password_reset"
    PRODUCT_CREATE = "product.create"
    PRODUCT_UPDATE = "product.update"
    PRODUCT_DELETE = "product.delete"
    STOCK_MOVEMENT = "stock.movement"
    SALE_CREATE = "sale.create"
    FORECAST_RUN = "forecast.run"
    REORDER_SETTINGS_UPDATE = "reorder_settings.update"
    DATA_IMPORT = "import.complete"


@dataclass(frozen=True)
class Actor:
    """İşlemi yapan kullanıcı ve bağlandığı adres."""

    tenant_id: UUID
    user_id: UUID
    ip_address: IpAddress | None


def record(
    session: AsyncSession,
    actor: Actor,
    action: AuditAction,
    entity_id: UUID,
    *,
    old: Mapping[str, object] | None = None,
    new: Mapping[str, object] | None = None,
) -> None:
    """Kaydı işlemle aynı transaction'a ekler. Parola, özet veya token verilmemelidir."""
    session.add(
        AuditLog(
            tenant_id=actor.tenant_id,
            user_id=actor.user_id,
            ip_address=actor.ip_address,
            action=action,
            entity_type=action.partition(".")[0],
            entity_id=entity_id,
            old_value=to_jsonable_python(old),
            new_value=to_jsonable_python(new),
            created_at=func.clock_timestamp(),
        )
    )


async def list_audit_logs(
    tenant_id: UUID, query: AuditLogQuery
) -> tuple[Sequence[AuditLog], str | None]:
    statement = select(AuditLog)
    if query.user_id is not None:
        statement = statement.where(AuditLog.user_id == query.user_id)
    if query.action is not None:
        statement = statement.where(AuditLog.action == query.action)
    if query.entity_id is not None:
        statement = statement.where(AuditLog.entity_id == query.entity_id)
    if query.date_from is not None:
        statement = statement.where(AuditLog.created_at >= query.date_from)
    if query.date_to is not None:
        statement = statement.where(AuditLog.created_at < query.date_to)
    async with tenant_session(tenant_id) as session:
        return await fetch_page(session, statement, query, [AuditLog.created_at, AuditLog.id])
