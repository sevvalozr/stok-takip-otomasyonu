from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth.passwords import hash_password, verify_password
from app.auth.sessions import IssuedTokens, lock_user, open_session
from app.core.client_ip import IpAddress
from app.database import find_tenant_id, tenant_session
from app.models import Tenant, User, UserRole
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction


class SlugTakenError(Exception):
    """Firma kodu başka bir firma tarafından kullanılıyor."""


async def register_tenant(
    name: str, slug: str, email: str, password: str, ip_address: IpAddress | None
) -> IssuedTokens:
    password_hash = await hash_password(password)
    tenant_id = uuid4()
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name=name, slug=slug))
        try:
            await session.flush()
        except IntegrityError as error:
            raise SlugTakenError from error
        user = User(
            tenant_id=tenant_id, email=email, password_hash=password_hash, role=UserRole.ADMIN
        )
        session.add(user)
        await session.flush()
        audit_service.record(
            session,
            Actor(tenant_id, user.id, ip_address),
            AuditAction.TENANT_REGISTER,
            tenant_id,
            new={"name": name, "slug": slug, "email": email, "role": user.role},
        )
        return open_session(session, user)


async def login(
    slug: str, email: str, password: str, ip_address: IpAddress | None
) -> IssuedTokens | None:
    tenant_id = await find_tenant_id(slug)
    if tenant_id is None:
        await verify_password(password, None)
        return None

    async with tenant_session(tenant_id) as session:
        found = await session.scalar(select(User).where(User.email == email, User.is_active))

    # Yavaş hash hesabı sırasında veritabanı bağlantısı tutulmaz.
    if not await verify_password(password, found.password_hash if found else None) or not found:
        return None

    async with tenant_session(tenant_id) as session:
        user = await lock_user(session, found.id)
        # Bu arada parola değiştiyse veya hesap kapandıysa oturum açılmaz.
        if user is None or user.password_hash != found.password_hash:
            return None
        actor = Actor(tenant_id, user.id, ip_address)
        audit_service.record(session, actor, AuditAction.LOGIN, user.id)
        return open_session(session, user)


async def record_failed_login(slug: str, email: str, ip_address: IpAddress | None) -> None:
    """Yanıttan sonra çalışır; ek süre hesabın var olduğunu belli etmez."""
    tenant_id = await find_tenant_id(slug)
    if tenant_id is None:
        return
    async with tenant_session(tenant_id) as session:
        user_id = await session.scalar(select(User.id).where(User.email == email))
        if user_id is not None:
            actor = Actor(tenant_id, user_id, ip_address)
            audit_service.record(session, actor, AuditAction.LOGIN_FAILED, user_id)
