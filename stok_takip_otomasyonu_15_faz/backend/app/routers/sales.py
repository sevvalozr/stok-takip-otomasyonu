from typing import Annotated

from fastapi import APIRouter, Query, status

from app.auth.dependencies import CurrentUser, StockEditor
from app.core.pagination import Page
from app.schemas.sales import SaleRequest, SaleResponse, SaleResult, SalesQuery
from app.services import sales_service

router = APIRouter(prefix="/sales", tags=["sales"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def record_sale(user: StockEditor, body: SaleRequest) -> SaleResult:
    """Bugünün satışını kaydeder ve stoktan düşer.

    Buradan girilen satışları ayrıca dosyayla yüklemeyin; iki kez sayılırlar.
    """
    current_stock, sale = await sales_service.record_sale(user.actor, body)
    return SaleResult(current_stock=current_stock, sale=SaleResponse.model_validate(sale))


@router.get("")
async def list_sales(
    user: CurrentUser, query: Annotated[SalesQuery, Query()]
) -> Page[SaleResponse]:
    sales, next_cursor = await sales_service.list_sales(user.tenant_id, query)
    items = [SaleResponse.model_validate(sale) for sale in sales]
    return Page(items=items, next_cursor=next_cursor)
