import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update

from app.auth.passwords import hash_password
from app.auth.sessions import lock_user, revoke_all_sessions
from app.auth.tokens import OpaqueToken, create_opaque_token, parse_opaque_token
from app.core.client_ip import IpAddress
from app.core.config import get_settings
from app.database import find_tenant_id, tenant_session
from app.models import PasswordResetToken, User
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.email import EmailDeliveryError, send_email

logger = logging.getLogger(__name__)


async def send_reset_email(slug: str, email: str) -> None:
    """Yanıttan sonra arka planda çalışır; hesabın varlığı yanıttan veya süresinden anlaşılmaz."""
    tenant_id = await find_tenant_id(slug)
    if tenant_id is None:
        return
    settings = get_settings()
    lifetime = timedelta(minutes=settings.password_reset_minutes)
    async with tenant_session(tenant_id) as session:
        user = await session.scalar(select(User).where(User.email == email, User.is_active))
        if user is None:
            return
        token, token_hash = create_opaque_token(tenant_id)
        session.add(
            PasswordResetToken(
                tenant_id=tenant_id,
                user_id=user.id,
                token_hash=token_hash,
                expires_at=datetime.now(UTC) + lifetime,
            )
        )
    # Token, sunucu günlüklerine düşmemesi için sorgu yerine URL parçasında (#) taşınır.
    link = f"{settings.frontend_url}/parola-sifirla#token={token}"
    body = (
        "Parolanızı sıfırlamak için bağlantıyı açın:\n\n"
        f"{link}\n\n"
        f"Bağlantı {settings.password_reset_minutes} dakika geçerlidir ve bir kez kullanılabilir.\n"
        "Bu isteği siz yapmadıysanız bu e-postayı yok sayın."
    )
    try:
        await send_email(email, "Parola sıfırlama", body)
    except EmailDeliveryError as error:
        # Traceback alıcı adresini içerebilir; yalnızca hata türü yazılır.
        logger.error("Sıfırlama e-postası gönderilemedi (kullanıcı %s): %s", user.id, error)


async def _valid_token_user(parsed: OpaqueToken) -> UUID | None:
    async with tenant_session(parsed.tenant_id) as session:
        return await session.scalar(
            select(PasswordResetToken.user_id).where(
                PasswordResetToken.token_hash == parsed.token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > datetime.now(UTC),
            )
        )


async def reset_password(raw_token: str, new_password: str, ip_address: IpAddress | None) -> bool:
    parsed = parse_opaque_token(raw_token)
    if parsed is None:
        return False
    # Geçersiz token'larda pahalı hash hesabı yapılmaz.
    user_id = await _valid_token_user(parsed)
    if user_id is None:
        return False
    password_hash = await hash_password(new_password)

    async with tenant_session(parsed.tenant_id) as session:
        user = await lock_user(session, user_id)
        now = datetime.now(UTC)
        used = await session.scalar(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.token_hash == parsed.token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
            .values(used_at=now)
            .returning(PasswordResetToken.id)
        )
        if user is None or used is None:
            return False
        user.password_hash = password_hash
        # Kullanıcının bekleyen diğer sıfırlama bağlantıları da geçersiz olur.
        await session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        await revoke_all_sessions(session, user_id)
        actor = Actor(parsed.tenant_id, user_id, ip_address)
        audit_service.record(session, actor, AuditAction.PASSWORD_RESET, user_id)
        return True
