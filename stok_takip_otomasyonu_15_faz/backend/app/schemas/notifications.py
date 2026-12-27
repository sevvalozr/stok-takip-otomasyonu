from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.pagination import CursorQuery
from app.models import NotificationType


class NotificationQuery(CursorQuery):
    unread: bool = False


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: NotificationType
    product_id: UUID | None
    is_urgent: bool
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None
    read_by: UUID | None
