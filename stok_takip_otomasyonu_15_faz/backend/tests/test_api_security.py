from collections.abc import AsyncIterator, Iterator

import pytest
from httpx2 import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import create_app
from tests.auth_helpers import PASSWORD, login, register

pytestmark = pytest.mark.anyio

ORIGIN = "http://localhost:3000"


async def test_cors_allows_only_configured_origin(client: AsyncClient) -> None:
    preflight = {"Access-Control-Request-Method": "POST"}
    allowed = await client.options("/auth/login", headers=preflight | {"Origin": ORIGIN})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == ORIGIN
    for origin in ("https://kotu.example", "http://localhost:3001", "null"):
        denied = await client.options("/auth/login", headers=preflight | {"Origin": origin})
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers


@pytest.mark.parametrize("value", ["*", "https://*.example.com", "ornek.com", "https://a.com/yol"])
async def test_unsafe_cors_setting_is_rejected(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", value)
    with pytest.raises(ValidationError):
        Settings()


async def test_security_headers_on_success_and_error(client: AsyncClient) -> None:
    for path in ("/health", "/users", "/yok"):
        headers = (await client.get(path)).headers
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert headers["content-security-policy"].startswith("default-src 'none'")
        assert "strict-transport-security" not in headers


async def test_unexpected_error_is_hidden_but_logged(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    application = create_app()

    @application.get("/patla")
    async def explode() -> None:
        raise RuntimeError("SELECT gizli FROM users")

    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="https://test") as http:
        response = await http.get("/patla", headers={"Origin": ORIGIN})
    assert response.status_code == 500
    assert set(response.json()) == {"detail", "error_id"}
    assert "gizli" not in response.text and "Traceback" not in response.text
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.json()["error_id"] in caplog.text and "SELECT gizli" in caplog.text


async def test_validation_error_does_not_echo_input(client: AsyncClient) -> None:
    body = {"company_slug": "x", "email": "bozuk", "password": "cok-gizli-parola", "ek": "alan"}
    response = await client.post("/auth/login", json=body)
    assert response.status_code == 422
    assert {tuple(item) for item in response.json()["detail"]} == {("type", "loc", "msg")}
    assert "cok-gizli-parola" not in response.text


async def test_unknown_query_and_control_characters_are_rejected(client: AsyncClient) -> None:
    admin = await register(client)
    for path in ("/auth/me?x=1", "/users?x=1", "/users?limit=101", "/users?limit=1;DROP"):
        assert (await client.get(path, headers=admin.headers)).status_code == 422, path
    for name in ("a\x00b", "a\x1b[31m", "a\ud800"):
        body = (
            '{"company_name": "%s", "company_slug": "abc", '
            '"email": "a@example.com", "password": "%s"}'
        )
        escaped = "".join(
            c if c.isascii() and c.isprintable() else f"\\u{ord(c):04x}" for c in name
        )
        response = await client.post(
            "/auth/register",
            content=body % (escaped, PASSWORD),
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422, escaped
        assert "Kontrol" in response.text


async def test_injection_strings_are_plain_data(client: AsyncClient) -> None:
    account = await register(client)
    attack = "' OR '1'='1'; DROP TABLE users; --"
    assert (await login(client, attack, account.email)).status_code == 401
    name = "<script>alert(1)</script> A < B " + attack
    response = await client.post(
        "/auth/register",
        json={
            "company_name": name,
            "company_slug": account.slug + "-2",
            "email": "a@example.com",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201
    assert response.headers["content-type"] == "application/json"
    assert (await login(client, account.slug, account.email)).status_code == 200


async def test_large_bodies_are_rejected(client: AsyncClient) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        for _ in range(20):
            yield b" " * 100_000

    declared = await client.post("/auth/logout", content=b" " * (1024 * 1024 + 1))
    chunked = await client.post("/auth/login", content=chunks())
    assert (declared.status_code, chunked.status_code) == (413, 413)


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://stok.example.com")
    monkeypatch.setenv("CORS_ORIGINS", "https://stok.example.com")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def test_production_hides_docs_and_sends_hsts(client: AsyncClient, production: None) -> None:
    transport = ASGITransport(app=create_app())
    async with AsyncClient(transport=transport, base_url="https://test") as http:
        for path in ("/docs", "/redoc", "/openapi.json"):
            response = await http.get(path)
            assert response.status_code == 404
            assert "strict-transport-security" in response.headers
