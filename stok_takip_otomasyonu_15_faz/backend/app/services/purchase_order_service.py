from uuid import UUID

from anyio import to_thread
from sqlalchemy import select

from app.core.clock import now
from app.database import tenant_session
from app.models import Product, Tenant
from app.purchase_orders.document import OrderLine, PurchaseOrder
from app.purchase_orders.excel import build_xlsx
from app.purchase_orders.pdf import build_pdf
from app.schemas.purchase_orders import OrderFormat, PurchaseOrderRequest
from app.services.errors import NotFoundError
from app.services.recommendation_service import get_settings


async def export_order(tenant_id: UUID, request: PurchaseOrderRequest) -> tuple[bytes, str]:
    """(dosya, form numarası) döndürür. Form kaydedilmez."""
    quantities = request.quantities()
    settings = await get_settings(tenant_id)
    async with tenant_session(tenant_id) as session:
        company = await session.scalar(select(Tenant.name).where(Tenant.id == tenant_id))
        rows = await session.scalars(
            select(Product).where(Product.id.in_(quantities), Product.deleted_at.is_(None))
        )
        products = {product.id: product for product in rows}
    if len(products) != len(quantities):
        raise NotFoundError("Formdaki bir ürün bulunamadı. Listeyi yenileyip yeniden deneyin.")
    order = PurchaseOrder(
        company=company or "",
        created_at=now(),
        currency=settings.currency,
        supplier=request.supplier,
        note=request.note,
        lines=[
            OrderLine(
                sku=products[product_id].sku,
                name=products[product_id].name,
                unit=products[product_id].unit,
                quantity=quantity,
                unit_cost=products[product_id].unit_cost,
            )
            for product_id, quantity in quantities.items()
        ],
    )
    build = build_pdf if request.format is OrderFormat.PDF else build_xlsx
    return await to_thread.run_sync(build, order), order.number
