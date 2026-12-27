from starlette.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


class CompressionMiddleware:
    """1 KB üzerindeki yanıtları sıkıştırır.

    Token içeren `/auth` yanıtları hariçtir: boyutları sır hakkında ipucu verebilir (BREACH).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=1024, compresslevel=5)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        excluded = scope["type"] != "http" or scope["path"].startswith("/auth")
        await (self.app if excluded else self.gzip)(scope, receive, send)
