from collections.abc import Sequence
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.core.clock import today
from app.core.pagination import fetch_page
from app.database import tenant_session
from app.models import MovementType, SalesHistory
from app.schemas.sales import SaleRequest, SalesQuery
from app.schemas.stocks import MovementRequest
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.product_service import lock_product
from app.services.stock_service import apply_movement


async def record_sale(actor: Actor, data: SaleRequest) -> tuple[Decimal, SalesHistory]:
    """Satışı ve stok çıkışını aynı transaction'da yazar."""
    exit_movement = MovementRequest(
        movement_type=MovementType.CIKIS, quantity=data.quantity, note="Satış"
    )
    async with tenant_session(actor.tenant_id) as session:
        product = await lock_product(session, data.product_id)
        await apply_movement(session, actor, product, exit_movement)
        sale = SalesHistory(tenant_id=actor.tenant_id, sale_date=today(), **data.model_dump())
        session.add(sale)
        await session.flush()
        await session.refresh(sale)  # yanıt, listedeki biçimle aynı olsun
        audit_service.record(
            session,
            actor,
            AuditAction.SALE_CREATE,
            sale.id,
            new=data.model_dump() | {"sale_date": sale.sale_date},
        )
        return product.current_stock, sale


async def list_sales(
    tenant_id: UUID, query: SalesQuery
) -> tuple[Sequence[SalesHistory], str | None]:
    statement = select(SalesHistory)
    if query.product_id is not None:
        statement = statement.where(SalesHistory.product_id == query.product_id)
    if query.date_from is not None:
        statement = statement.where(SalesHistory.sale_date >= query.date_from)
    if query.date_to is not None:
        statement = statement.where(SalesHistory.sale_date <= query.date_to)
    async with tenant_session(tenant_id) as session:
        return await fetch_page(
            session, statement, query, [SalesHistory.sale_date, SalesHistory.id]
        )
