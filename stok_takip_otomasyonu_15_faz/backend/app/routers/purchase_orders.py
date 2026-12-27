from fastapi import APIRouter, Response

from app.auth.dependencies import StockEditor
from app.core.rate_limit import EXPORT_LIMIT, enforce_limit
from app.schemas.purchase_orders import OrderFormat, PurchaseOrderRequest
from app.services import purchase_order_service

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])

_MEDIA_TYPES = {
    OrderFormat.PDF: "application/pdf",
    OrderFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.post("/export", response_class=Response)
async def export_order(user: StockEditor, body: PurchaseOrderRequest) -> Response:
    """Satın alma formu dosyası. Form kaydedilmez, öneri listesi değişmez."""
    await enforce_limit("export", str(user.user_id), EXPORT_LIMIT)
    content, number = await purchase_order_service.export_order(user.tenant_id, body)
    return Response(
        content,
        media_type=_MEDIA_TYPES[body.format],
        headers={"Content-Disposition": f'attachment; filename="{number}.{body.format}"'},
    )
