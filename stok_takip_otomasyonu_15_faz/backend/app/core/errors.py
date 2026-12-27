import logging
from uuid import uuid4

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.pagination import InvalidCursorError
from app.services.errors import ConflictError, NotFoundError, UnavailableError

logger = logging.getLogger(__name__)


async def _not_found(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status.HTTP_404_NOT_FOUND)


async def _conflict(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status.HTTP_409_CONFLICT)


async def _unavailable(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status.HTTP_503_SERVICE_UNAVAILABLE)


async def _validation_error(_: Request, error: Exception) -> JSONResponse:
    # Varsayılan yanıt gönderilen değeri (ör. parolayı) geri yansıtır; burada çıkarılır.
    assert isinstance(error, RequestValidationError)
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status.HTTP_422_UNPROCESSABLE_CONTENT)


class UnexpectedErrorMiddleware:
    """Beklenmeyen hatanın ayrıntısını günlüğe yazar, istemciye yalnızca hata kodu verir.

    CORS ve güvenlik başlıkları eklenebilsin diye bu katman onların içinde çalışır.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def track_start(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, track_start)
        except Exception:
            error_id = uuid4().hex
            logger.exception("Beklenmeyen hata %s: %s %s", error_id, scope["method"], scope["path"])
            if started:
                raise
            response = JSONResponse(
                {"detail": "Beklenmeyen bir hata oluştu.", "error_id": error_id},
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
            await response(scope, receive, send)


async def _invalid_cursor(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Geçersiz sayfa imleci."}, status.HTTP_422_UNPROCESSABLE_CONTENT)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(NotFoundError, _not_found)
    app.add_exception_handler(ConflictError, _conflict)
    app.add_exception_handler(UnavailableError, _unavailable)
    app.add_exception_handler(InvalidCursorError, _invalid_cursor)
