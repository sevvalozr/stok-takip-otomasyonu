from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, IPvAnyAddress

from app.core.pagination import CursorQuery


class AuditLogQuery(CursorQuery):
    user_id: UUID | None = None
    action: str | None = Field(default=None, max_length=50)
    entity_id: UUID | None = None
    date_from: AwareDatetime | None = None
    date_to: AwareDatetime | None = Field(default=None, description="Bu an dahil değildir")


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    user_id: UUID | None
    ip_address: IPvAnyAddress | None
    action: str
    entity_type: str
    entity_id: UUID | None
    old_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
