from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr

from app.models import UserRole
from app.schemas.base import StrictRequest

Email = Annotated[EmailStr, Field(max_length=320), AfterValidator(str.lower)]
Slug = Annotated[str, Field(min_length=3, max_length=63, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class RegisterRequest(StrictRequest):
    company_name: str = Field(min_length=2, max_length=200)
    company_slug: Slug
    email: Email
    password: NewPassword


class LoginRequest(StrictRequest):
    company_slug: str = Field(max_length=63)
    email: Email
    password: SecretStr = Field(max_length=128)


class PasswordResetRequest(StrictRequest):
    company_slug: str = Field(max_length=63)
    email: Email


class PasswordResetConfirm(StrictRequest):
    token: SecretStr = Field(max_length=200)
    new_password: NewPassword


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class MeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    tenant_id: UUID
    email: str
    role: UserRole


class MessageResponse(BaseModel):
    message: str
