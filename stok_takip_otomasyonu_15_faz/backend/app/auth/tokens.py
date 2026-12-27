import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal, NamedTuple
from uuid import UUID

import jwt
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

ALGORITHM = "HS256"
ISSUER = "stok-takip"


class AccessClaims(BaseModel):
    sub: UUID
    tid: UUID
    sid: UUID
    typ: Literal["access"]


class OpaqueToken(NamedTuple):
    """`<firma kimliği>.<rastgele sır>`; firma kimliği RLS bağlamını kurmak için taşınır."""

    tenant_id: UUID
    token_hash: str


def create_access_token(user_id: UUID, tenant_id: UUID, session_id: UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "iss": ISSUER,
        "typ": "access",
        "sub": str(user_id),
        "tid": str(tenant_id),
        "sid": str(session_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> AccessClaims | None:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
        return AccessClaims.model_validate(payload)
    except (jwt.InvalidTokenError, ValidationError):
        return None


def _hash(secret: str) -> str:
    # Sır 256 bit rastgele olduğundan hızlı özet yeterlidir.
    return hashlib.sha256(secret.encode()).hexdigest()


def create_opaque_token(tenant_id: UUID) -> tuple[str, str]:
    """(istemciye verilecek token, saklanacak özet) döndürür."""
    secret = secrets.token_urlsafe(32)
    return f"{tenant_id.hex}.{secret}", _hash(secret)


def parse_opaque_token(token: str) -> OpaqueToken | None:
    tenant_hex, separator, secret = token.partition(".")
    if not separator or not secret:
        return None
    try:
        return OpaqueToken(UUID(hex=tenant_hex), _hash(secret))
    except ValueError:
        return None
