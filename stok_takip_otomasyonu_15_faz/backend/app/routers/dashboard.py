from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser
from app.schemas.dashboard import CategoryList, DashboardSummary, PeriodQuery, TopProductList
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
async def get_summary(
    user: CurrentUser, query: Annotated[PeriodQuery, Query()]
) -> DashboardSummary:
    return await dashboard_service.get_summary(user.tenant_id, query.days)


@router.get("/categories")
async def get_categories(user: CurrentUser) -> CategoryList:
    return await dashboard_service.get_categories(user.tenant_id)


@router.get("/top-products")
async def get_top_products(
    user: CurrentUser, query: Annotated[PeriodQuery, Query()]
) -> TopProductList:
    return await dashboard_service.get_top_products(user.tenant_id, query.days)
