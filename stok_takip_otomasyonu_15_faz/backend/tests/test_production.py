"""Canlı ortam korumaları: günlük maskeleme, ölçümler, Sentry süzgeci ve ayar denetimi."""

import json
import logging
import sys
from functools import partial
from typing import Any, ClassVar, cast

import pytest
import sentry_sdk
from httpx2 import ASGITransport, AsyncClient
from pydantic import SecretStr, ValidationError
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport
from sentry_sdk.types import Event
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import Settings, get_settings
from app.core.logs import MaskingFormatter, mask
from app.core.monitoring import scrub, start_monitoring
from app.main import app
from tests.auth_helpers import login, register

SECRET = "Cok-Gizli.Deger9"


@pytest.mark.parametrize(
    "line",
    [
        f"password={SECRET}",
        f'{{"new_password": "{SECRET}"}}',
        f"{{'refresh_token': '{SECRET}'}}",
        f"JWT_SECRET_KEY={SECRET}",
        f"Authorization: Bearer {SECRET}",
        f"Cookie: refresh_token={SECRET}; diger=1",
        f"postgresql+asyncpg://stok_app:{SECRET}@db:5432/stok",
        f"redis://:{SECRET}@redis:6379/0",
        f"parola: {SECRET}",
        f"eyJhbGciOiJIUzI1NiJ9.{SECRET}",
    ],
)
def test_secret_is_masked(line: str) -> None:
    assert SECRET not in mask(line)


def test_email_is_masked_and_plain_text_is_kept() -> None:
    assert mask("ayse.yilmaz@firma.com.tr giremedi") == "[e-posta] giremedi"
    assert (
        mask("Hız sınırı sayaçlarına ulaşılamıyor: 3") == "Hız sınırı sayaçlarına ulaşılamıyor: 3"
    )


def test_formatter_masks_traceback() -> None:
    try:
        raise ValueError(f"token={SECRET}")
    except ValueError:
        record = logging.LogRecord("x", 40, __file__, 1, "%s", ("hata",), sys.exc_info())
    output = MaskingFormatter().format(record)
    assert "ValueError" in output
    assert SECRET not in output


def test_sentry_event_has_no_personal_data() -> None:
    event: Event = {
        "request": {"data": SECRET},
        "user": {"email": "a@firma.com"},
        "server_name": "bilgisayar",
        "exception": {
            "values": [
                {
                    "type": "ValueError",
                    "value": f"password={SECRET}",
                    "stacktrace": {"frames": [{"function": "f", "vars": {"x": SECRET}}]},
                }
            ]
        },
    }
    cleaned = scrub(event, {})
    assert SECRET not in json.dumps(cleaned)
    assert set(cleaned) == {"exception"}
    assert "ValueError" in json.dumps(cleaned)


class Capture(Transport):
    """Sentry'ye gidecek her şeyi ağ yerine listeye yazar."""

    items: ClassVar[list[tuple[str, str]]] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        for item in envelope.items:
            self.items.append((str(item.type), item.get_bytes().decode()))


def test_sentry_receives_only_scrubbed_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    Capture.items.clear()
    monkeypatch.setattr(get_settings(), "sentry_dsn", SecretStr("http://k@127.0.0.1:1/1"))
    monkeypatch.setattr("sentry_sdk.init", partial(sentry_sdk.init, transport=Capture))
    logger = logging.getLogger("tests.sentry")
    try:
        start_monitoring()
        logger.warning("sıradan satır ayse@firma.com")
        try:
            raise ValueError(f"password={SECRET}")
        except ValueError:
            logger.exception("Beklenmeyen hata: ayse@firma.com")
        sentry_sdk.flush(2)
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)
    assert [kind for kind, _ in Capture.items] == ["event"]
    body = Capture.items[0][1]
    assert "ValueError" in body
    assert SECRET not in body
    assert "firma.com" not in body


def _settings(**changes: str) -> Settings:
    values = {
        "environment": "production",
        "frontend_url": "https://stok.example.com",
        "cors_origins": "https://stok.example.com",
    }
    return Settings(**(values | changes))  # type: ignore[arg-type]


def test_production_requires_https() -> None:
    assert _settings().environment == "production"
    for name in ("frontend_url", "cors_origins"):
        with pytest.raises(ValidationError, match="https"):
            _settings(**{name: "http://stok.example.com"})


@pytest.mark.anyio
async def test_refresh_cookie_follows_api_prefix(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "api_prefix", "/api")
    account = await register(client)
    response = await login(client, account.slug, account.email)
    assert "path=/api/auth" in response.headers["set-cookie"].lower()


@pytest.mark.anyio
async def test_metrics_use_route_template(client: AsyncClient) -> None:
    await client.get("/products/0190aaaa-0000-7000-8000-000000000000")
    await client.get("/boyle-bir-sayfa-yok")
    body = (await client.get("/metrics")).text
    assert 'route="/products/{product_id}"' in body
    assert "0190aaaa" not in body
    assert "boyle-bir-sayfa-yok" not in body


@pytest.mark.anyio
@pytest.mark.parametrize(("peer", "blocked"), [("10.9.0.2", False), ("10.9.0.77", True)])
async def test_forwarded_address_is_trusted_only_from_proxy(
    client: AsyncClient, peer: str, blocked: bool
) -> None:
    """Güvenilmeyen adres başlığı değiştirerek giriş sınırını aşamaz; vekil ise aktarabilir."""
    wrapped = ProxyHeadersMiddleware(cast(Any, app), trusted_hosts="10.9.0.2")
    transport = ASGITransport(app=cast(Any, wrapped), client=(peer, 1234))
    async with AsyncClient(transport=transport, base_url="https://test") as http:
        codes = [
            (
                await http.post(
                    "/auth/login",
                    # Hesap başına ayrı sınır karışmasın diye her deneme başka firmayadır
                    json={
                        "company_slug": f"yok-firma-{index}",
                        "email": "a@example.com",
                        "password": "yanlis-parola-1",
                    },
                    headers={"X-Forwarded-For": f"198.51.100.{index}"},
                )
            ).status_code
            for index in range(12)
        ]
    assert (429 in codes) is blocked
