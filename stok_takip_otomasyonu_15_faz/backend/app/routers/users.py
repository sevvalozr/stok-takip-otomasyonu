from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import AdminUser
from app.auth.passwords import hash_password
from app.database import tenant_session
from app.models import User
from app.schemas.base import PageQuery
from app.schemas.users import UserCreateRequest, UserResponse
from app.services import audit_service
from app.services.audit_service import AuditAction

router = APIRouter(prefix="/users", tags=["users"])


@router.get("")
async def list_users(admin: AdminUser, page: Annotated[PageQuery, Query()]) -> list[UserResponse]:
    async with tenant_session(admin.tenant_id) as session:
        users = await session.scalars(
            select(User).order_by(User.id).limit(page.limit).offset(page.offset)
        )
        return [UserResponse.model_validate(user) for user in users]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(admin: AdminUser, body: UserCreateRequest) -> UserResponse:
    user = User(
        tenant_id=admin.tenant_id,
        email=body.email,
        password_hash=await hash_password(body.password.get_secret_value()),
        role=body.role,
    )
    try:
        async with tenant_session(admin.tenant_id) as session:
            session.add(user)
            await session.flush()
            audit_service.record(
                session,
                admin.actor,
                AuditAction.USER_CREATE,
                user.id,
                new={"email": user.email, "role": user.role},
            )
    except IntegrityError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu e-posta zaten kayıtlı.") from error
    return UserResponse.model_validate(user)
