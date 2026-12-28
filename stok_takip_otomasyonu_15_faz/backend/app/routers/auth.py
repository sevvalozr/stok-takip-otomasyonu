from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, HTTPException, Response, status
from fastapi.responses import JSONResponse
from starlette.background import BackgroundTask

from app.auth.accounts import SlugTakenError, login, record_failed_login, register_tenant
from app.auth.dependencies import CurrentUser
from app.auth.password_reset import reset_password, send_reset_email
from app.auth.sessions import IssuedTokens, close_session, rotate_session
from app.core.client_ip import ClientIp
from app.core.config import get_settings
from app.core.rate_limit import enforce_account_limit
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    MeResponse,
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_NAME = "refresh_token"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME, max_length=200)]


def _token_response(response: Response, tokens: IssuedTokens) -> AccessTokenResponse:
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        COOKIE_NAME,
        tokens.refresh_token,
        max_age=int((tokens.refresh_expires_at - datetime.now(UTC)).total_seconds()),
        path=get_settings().api_prefix + router.prefix,
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return AccessTokenResponse(
        access_token=tokens.access_token, expires_in=get_settings().access_token_minutes * 60
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest, response: Response, ip_address: ClientIp
) -> AccessTokenResponse:
    try:
        tokens = await register_tenant(
            body.company_name,
            body.company_slug,
            body.email,
            body.password.get_secret_value(),
            ip_address,
        )
    except SlugTakenError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu firma kodu kullanılıyor.") from error
    return _token_response(response, tokens)


@router.post("/login", response_model=AccessTokenResponse)
async def login_user(
    body: LoginRequest, response: Response, ip_address: ClientIp
) -> AccessTokenResponse | JSONResponse:
    await enforce_account_limit("login", body.company_slug, body.email)
    tokens = await login(
        body.company_slug, body.email, body.password.get_secret_value(), ip_address
    )
    if tokens is None:
        return JSONResponse(
            {"detail": "Firma kodu, e-posta veya parola hatalı."},
            status.HTTP_401_UNAUTHORIZED,
            background=BackgroundTask(
                record_failed_login, body.company_slug, body.email, ip_address
            ),
        )
    return _token_response(response, tokens)


@router.post("/refresh")
async def refresh(response: Response, refresh_token: RefreshCookie = None) -> AccessTokenResponse:
    tokens = await rotate_session(refresh_token) if refresh_token else None
    if tokens is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum geçersiz veya süresi dolmuş.")
    return _token_response(response, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response, ip_address: ClientIp, refresh_token: RefreshCookie = None
) -> None:
    if refresh_token:
        await close_session(refresh_token, ip_address)
    response.delete_cookie(
        COOKIE_NAME,
        path=get_settings().api_prefix + router.prefix,
        secure=True,
        httponly=True,
        samesite="strict",
    )


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
async def request_password_reset(
    body: PasswordResetRequest, background: BackgroundTasks
) -> MessageResponse:
    await enforce_account_limit("password-reset", body.company_slug, body.email)
    background.add_task(send_reset_email, body.company_slug, body.email)
    return MessageResponse(message="Hesap varsa sıfırlama bağlantısı e-posta ile gönderildi.")


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm_password_reset(body: PasswordResetConfirm, ip_address: ClientIp) -> None:
    if not await reset_password(
        body.token.get_secret_value(), body.new_password.get_secret_value(), ip_address
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Sıfırlama bağlantısı geçersiz veya süresi dolmuş."
        )


@router.get("/me")
async def me(principal: CurrentUser) -> MeResponse:
    return MeResponse.model_validate(principal)
