from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import create_access_token, create_opaque_token, parse_opaque_token
from app.core.client_ip import IpAddress
from app.core.config import get_settings
from app.database import tenant_session
from app.models import RefreshToken, Tenant, User
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction

# Sayfa, yenileme yanıtı gelmeden kapanırsa (hızlı F5) tarayıcı eski token'ı yeniden gönderir.
REUSE_TOLERANCE = timedelta(seconds=10)


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    refresh_expires_at: datetime


async def lock_user(session: AsyncSession, user_id: UUID) -> User | None:
    """Aktif kullanıcıyı kilitler; oturum ve parola işlemleri kullanıcı başına sıraya girer."""
    return await session.scalar(
        select(User)
        .where(User.id == user_id, User.is_active)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )


async def _tenant_is_active(session: AsyncSession, tenant_id: UUID) -> bool:
    return bool(await session.scalar(select(Tenant.is_active).where(Tenant.id == tenant_id)))


def _issue(
    session: AsyncSession, user: User, session_id: UUID, expires_at: datetime
) -> IssuedTokens:
    token, token_hash = create_opaque_token(user.tenant_id)
    session.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            session_id=session_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
    )
    access_token = create_access_token(user.id, user.tenant_id, session_id)
    return IssuedTokens(access_token, token, expires_at)


def open_session(session: AsyncSession, user: User) -> IssuedTokens:
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days)
    return _issue(session, user, uuid4(), expires_at)


async def rotate_session(raw_token: str) -> IssuedTokens | None:
    """Refresh token'ı yenisiyle değiştirir; eskiden kullanılmışsa oturumu iptal eder."""
    parsed = parse_opaque_token(raw_token)
    if parsed is None:
        return None
    async with tenant_session(parsed.tenant_id) as session:
        token = await session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == parsed.token_hash)
        )
        if token is None:
            return None
        user = await lock_user(session, token.user_id)
        # Kilit beklenirken token başka bir istekte kullanılmış olabilir.
        await session.refresh(token)
        now = datetime.now(UTC)
        if token.used_at is not None and now - token.used_at > REUSE_TOLERANCE:
            await _revoke(session, token.session_id)
            return None
        if (
            user is None
            or token.revoked_at is not None
            or token.expires_at <= now
            or not await _tenant_is_active(session, parsed.tenant_id)
        ):
            return None
        # Oturumda tek geçerli token kalır. Tolerans içinde yeniden kullanımda ilk yanıtın
        # token'ı da kullanılmış sayılır: çalınmışsa, asıl sahibinin sonraki yenilemesi oturumu
        # iptal eder.
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.session_id == token.session_id, RefreshToken.used_at.is_(None))
            .values(used_at=now)
        )
        # Süre uzatılmaz: oturum, girişten sonra en fazla refresh_token_days yaşar.
        return _issue(session, user, token.session_id, token.expires_at)


async def _revoke(session: AsyncSession, session_id: UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def close_session(raw_token: str, ip_address: IpAddress | None) -> None:
    parsed = parse_opaque_token(raw_token)
    if parsed is None:
        return
    async with tenant_session(parsed.tenant_id) as session:
        token = await session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == parsed.token_hash)
        )
        if token is not None:
            await lock_user(session, token.user_id)
            await session.refresh(token)
            if token.revoked_at is None:
                await _revoke(session, token.session_id)
                actor = Actor(parsed.tenant_id, token.user_id, ip_address)
                audit_service.record(session, actor, AuditAction.LOGOUT, token.user_id)


async def revoke_all_sessions(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
