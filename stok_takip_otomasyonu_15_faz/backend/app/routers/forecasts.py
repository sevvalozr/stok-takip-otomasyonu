from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser
from app.core.pagination import CursorQuery, Page
from app.ml_engine.intervals import SPANS
from app.models import ForecastTotal
from app.schemas.forecasts import (
    DailyForecast,
    ForecastTotalResponse,
    ProductForecastResponse,
    SalesHistoryResponse,
    TotalInterval,
)
from app.schemas.recommendations import ReorderInputsResponse
from app.services import forecast_service, history_service, recommendation_service

router = APIRouter(tags=["forecasts"])


def _fields(total: ForecastTotal) -> dict[str, Any]:
    names = ForecastTotalResponse.model_fields.keys() - {"totals"}
    intervals = [
        TotalInterval(
            days=days,
            lower_bound=getattr(total, f"lower_{days}"),
            expected_demand=getattr(total, f"expected_{days}"),
            upper_bound=getattr(total, f"upper_{days}"),
        )
        for days in SPANS[1:]
    ]
    return {name: getattr(total, name) for name in names} | {"totals": intervals}


@router.get("/forecasts")
async def list_forecasts(
    user: CurrentUser, query: Annotated[CursorQuery, Query()]
) -> Page[ForecastTotalResponse]:
    totals, next_cursor = await forecast_service.list_totals(user.tenant_id, query)
    items = [ForecastTotalResponse(**_fields(total)) for total in totals]
    return Page(items=items, next_cursor=next_cursor)


@router.get("/products/{product_id}/sales-history")
async def get_sales_history(
    user: CurrentUser, product_id: UUID, days: Annotated[int, Query(ge=30, le=730)] = 365
) -> SalesHistoryResponse:
    """Bugün henüz bitmediği için dahil edilmez."""
    history = await history_service.get_sales_history(user.tenant_id, product_id, days)
    return SalesHistoryResponse(days=history)


@router.get("/products/{product_id}/reorder")
async def get_product_reorder(user: CurrentUser, product_id: UUID) -> ReorderInputsResponse:
    """Senaryo hesabının girdileri ve bu ürünün sipariş önerisi."""
    return await recommendation_service.get_product_reorder(user.tenant_id, product_id)


@router.get("/products/{product_id}/forecast")
async def get_product_forecast(user: CurrentUser, product_id: UUID) -> ProductForecastResponse:
    total, daily = await forecast_service.get_product_forecast(user.tenant_id, product_id)
    return ProductForecastResponse(
        **_fields(total), daily=[DailyForecast.model_validate(day) for day in daily]
    )
