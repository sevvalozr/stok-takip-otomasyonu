from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import AdminUser, CurrentUser
from app.core.pagination import CursorQuery, Page
from app.schemas.recommendations import RecommendationResponse, ReorderSettingsBody
from app.services import recommendation_service

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("")
async def list_recommendations(
    user: CurrentUser, query: Annotated[CursorQuery, Query()]
) -> Page[RecommendationResponse]:
    """Önümüzdeki 90 günde sipariş verilmesi gereken ürünler; en acil olan önce."""
    items, next_cursor = await recommendation_service.list_recommendations(user.tenant_id, query)
    return Page(items=items, next_cursor=next_cursor)


@router.get("/settings")
async def get_settings(user: CurrentUser) -> ReorderSettingsBody:
    return await recommendation_service.get_settings(user.tenant_id)


@router.put("/settings")
async def update_settings(user: AdminUser, body: ReorderSettingsBody) -> ReorderSettingsBody:
    return await recommendation_service.update_settings(user.actor, body)
