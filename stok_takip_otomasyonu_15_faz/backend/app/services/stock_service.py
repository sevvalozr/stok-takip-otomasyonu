from collections.abc import Sequence
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorQuery, fetch_page
from app.database import tenant_session
from app.events.low_stock import handle_stock_change
from app.models import MovementType, Product, StockMovement
from app.schemas.stocks import CountRequest, MovementRequest
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.errors import ConflictError, NotFoundError
from app.services.product_service import lock_product

MAX_STOCK = Decimal("99999999999.999")  # numeric(14,3)


def _stock_change(current: Decimal, data: MovementRequest | CountRequest) -> Decimal:
    if isinstance(data, CountRequest):
        return data.counted_quantity - current
    return -data.quantity if data.movement_type is MovementType.CIKIS else data.quantity


async def apply_movement(
    session: AsyncSession, actor: Actor, product: Product, data: MovementRequest | CountRequest
) -> StockMovement | None:
    """Kilitli ürünün bakiyesini, hareketini, denetim kaydını ve uyarısını birlikte yazar."""
    change = _stock_change(product.current_stock, data)
    if change == 0:
        return None
    old_stock = product.current_stock
    new_stock = old_stock + change
    if new_stock < 0:
        raise ConflictError("Yetersiz stok.")
    if new_stock > MAX_STOCK:
        raise ConflictError("Stok miktarı üst sınırı aşıyor.")

    product.current_stock = new_stock
    movement = StockMovement(
        tenant_id=actor.tenant_id,
        product_id=product.id,
        user_id=actor.user_id,
        movement_type=data.movement_type,
        quantity=change if isinstance(data, CountRequest) else data.quantity,
        note=data.note,
        # Kilit alındıktan sonraki an; geçmiş, işlenme sırasıyla aynı olur.
        created_at=func.clock_timestamp(),
    )
    session.add(movement)
    audit_service.record(
        session,
        actor,
        AuditAction.STOCK_MOVEMENT,
        product.id,
        old={"current_stock": old_stock},
        new={
            "current_stock": new_stock,
            "movement_type": movement.movement_type,
            "quantity": movement.quantity,
        },
    )
    await handle_stock_change(session, product, old_stock)
    await session.flush()
    return movement


async def record_movement(
    actor: Actor, product_id: UUID, data: MovementRequest | CountRequest
) -> tuple[Decimal, StockMovement | None]:
    """(yeni bakiye, hareket) döndürür."""
    async with tenant_session(actor.tenant_id) as session:
        product = await lock_product(session, product_id)
        movement = await apply_movement(session, actor, product, data)
        return product.current_stock, movement


async def list_movements(
    tenant_id: UUID, product_id: UUID, query: CursorQuery
) -> tuple[Sequence[StockMovement], str | None]:
    """Silinmiş ürünlerin geçmişi de okunabilir."""
    async with tenant_session(tenant_id) as session:
        if await session.scalar(select(Product.id).where(Product.id == product_id)) is None:
            raise NotFoundError("Ürün bulunamadı.")
        statement = select(StockMovement).where(StockMovement.product_id == product_id)
        return await fetch_page(
            session, statement, query, [StockMovement.created_at, StockMovement.id]
        )
