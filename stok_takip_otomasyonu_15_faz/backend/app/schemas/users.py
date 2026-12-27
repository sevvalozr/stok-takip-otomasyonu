from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import UserRole
from app.schemas.auth import Email, NewPassword
from app.schemas.base import StrictRequest


class UserCreateRequest(StrictRequest):
    email: Email
    password: NewPassword
    role: UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
