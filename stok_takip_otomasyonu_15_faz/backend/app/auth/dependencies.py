from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.auth.tokens import decode_access_token
from app.core.client_ip import ClientIp, IpAddress
from app.database import tenant_session
from app.models import RefreshToken, Tenant, User, UserRole
from app.services.audit_service import Actor

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    tenant_id: UUID
    email: str
    role: UserRole
    ip_address: IpAddress | None

    @property
    def actor(self) -> Actor:
        return Actor(self.tenant_id, self.user_id, self.ip_address)


async def get_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    ip_address: ClientIp,
) -> Principal:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Oturum geçersiz veya süresi dolmuş.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    claims = decode_access_token(credentials.credentials) if credentials else None
    if claims is None:
        raise unauthorized

    # Rol ve durum token'dan değil veritabanından okunur; iptaller anında etkili olur.
    session_active = (
        select(RefreshToken.id)
        .where(
            RefreshToken.session_id == claims.sid,
            RefreshToken.user_id == claims.sub,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.used_at.is_(None),
            RefreshToken.expires_at > datetime.now(UTC),
        )
        .exists()
    )
    async with tenant_session(claims.tid) as session:
        user = await session.scalar(
            select(User)
            .join(Tenant, Tenant.id == User.tenant_id)
            .where(User.id == claims.sub, User.is_active, Tenant.is_active, session_active)
        )
    if user is None:
        raise unauthorized
    return Principal(user.id, user.tenant_id, user.email, user.role, ip_address)


CurrentUser = Annotated[Principal, Depends(get_principal)]


def require_roles(*roles: UserRole) -> Callable[[Principal], Awaitable[Principal]]:
    """Yalnızca verilen rollere izin verir; diğer roller 403 alır."""

    async def check(principal: CurrentUser) -> Principal:
        if principal.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu işlem için yetkiniz yok.")
        return principal

    return check


AdminUser = Annotated[Principal, Depends(require_roles(UserRole.ADMIN))]
StockEditor = Annotated[Principal, Depends(require_roles(UserRole.ADMIN, UserRole.DEPO_SORUMLUSU))]
