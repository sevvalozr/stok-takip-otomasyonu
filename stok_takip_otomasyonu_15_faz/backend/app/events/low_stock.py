from dataclasses import asdict, dataclass
from decimal import Decimal

from pydantic_core import to_jsonable_python
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification, NotificationType, Product


@dataclass(frozen=True)
class LowStockEvent:
    sku: str
    name: str
    current_stock: Decimal
    min_stock_threshold: Decimal
    safety_stock: Decimal


def _severity(product: Product, stock: Decimal) -> int:
    """0: yeterli, 1: kritik eşiğin altında, 2: emniyet stoğunun da altında."""
    if stock >= product.min_stock_threshold:
        return 0
    return 2 if stock < product.safety_stock else 1


async def handle_stock_change(session: AsyncSession, product: Product, old_stock: Decimal) -> None:
    """Stok daha kritik bir seviyeye indiyse, hareketle aynı transaction'da bildirim yazar.

    Seviye değişmedikçe bildirim tekrarlanmaz. Ürün satırı kilitli olmalıdır.
    """
    severity = _severity(product, product.current_stock)
    if severity <= _severity(product, old_stock):
        return
    event = LowStockEvent(
        sku=product.sku,
        name=product.name,
        current_stock=product.current_stock,
        min_stock_threshold=product.min_stock_threshold,
        safety_stock=product.safety_stock,
    )
    session.add(
        Notification(
            tenant_id=product.tenant_id,
            type=NotificationType.LOW_STOCK,
            product_id=product.id,
            is_urgent=severity == 2,
            data=to_jsonable_python(asdict(event)),
            created_at=func.clock_timestamp(),
        )
    )
