from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser, StockEditor
from app.core.pagination import Page
from app.schemas.notifications import NotificationQuery, NotificationResponse
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    user: CurrentUser, query: Annotated[NotificationQuery, Query()]
) -> Page[NotificationResponse]:
    notifications, next_cursor = await notification_service.list_notifications(
        user.tenant_id, query
    )
    items = [NotificationResponse.model_validate(item) for item in notifications]
    return Page(items=items, next_cursor=next_cursor)


@router.post("/{notification_id}/read")
async def mark_read(user: StockEditor, notification_id: UUID) -> NotificationResponse:
    notification = await notification_service.mark_read(
        user.tenant_id, user.user_id, notification_id
    )
    return NotificationResponse.model_validate(notification)
