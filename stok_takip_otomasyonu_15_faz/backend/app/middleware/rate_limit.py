import logging
from ipaddress import IPv6Address, ip_network

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.auth.tokens import decode_access_token
from app.core.client_ip import client_ip
from app.core.rate_limit import (
    API_LIMIT,
    AUTH_LIMIT,
    TOO_MANY_REQUESTS,
    UNAVAILABLE,
    RateLimitUnavailableError,
    hit,
)

logger = logging.getLogger(__name__)

EXEMPT_PATHS = frozenset({"/health"})
AUTH_PATHS = frozenset(
    {
        "/auth/login",
        "/auth/register",
        "/auth/password-reset/request",
        "/auth/password-reset/confirm",
    }
)


def client_address(scope: Scope) -> str:
    address = client_ip(scope)
    if isinstance(address, IPv6Address):
        # Tek abone genelde /64 bloğun tamamına sahiptir.
        return str(ip_network((address, 64), strict=False))
    return str(address)


def _user_or_address(scope: Scope) -> str:
    scheme, _, token = Headers(scope=scope).get("authorization", "").partition(" ")
    claims = decode_access_token(token) if scheme.lower() == "bearer" else None
    return f"user:{claims.sub}" if claims else f"ip:{client_address(scope)}"


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        path = scope["path"]
        is_auth = path in AUTH_PATHS
        try:
            if is_auth:
                retry_after = await hit(f"ip:{path}", client_address(scope), AUTH_LIMIT)
            else:
                retry_after = await hit("api", _user_or_address(scope), API_LIMIT)
        except RateLimitUnavailableError as error:
            logger.warning("Hız sınırı sayaçlarına ulaşılamıyor: %s", error)
            if is_auth:
                response = JSONResponse(
                    {"detail": UNAVAILABLE}, status.HTTP_503_SERVICE_UNAVAILABLE
                )
                await response(scope, receive, send)
                return
            retry_after = 0

        if retry_after:
            response = JSONResponse(
                {"detail": TOO_MANY_REQUESTS},
                status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
