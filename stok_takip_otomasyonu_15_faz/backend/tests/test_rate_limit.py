import asyncio

import pytest
from httpx2 import ASGITransport, AsyncClient
from redis.asyncio import Redis

from app.core.rate_limit import hit
from app.core.redis import create_redis
from app.main import app
from tests.auth_helpers import PASSWORD, add_user, login, register

pytestmark = pytest.mark.anyio


def client_from(address: str) -> AsyncClient:
    transport = ASGITransport(app=app, client=(address, 1000))
    return AsyncClient(transport=transport, base_url="https://test")


async def test_sixth_login_from_same_address_is_limited(client: AsyncClient) -> None:
    account = await register(client)
    statuses = [
        (await login(client, account.slug, f"u{n}@example.com")).status_code for n in range(5)
    ]
    assert statuses == [401] * 5
    # Doğru parola da sınırı aşamaz; sahte başlık IP'yi değiştirmez.
    body = {"company_slug": account.slug, "email": account.email, "password": PASSWORD}
    blocked = await client.post(
        "/auth/login", json=body, headers={"X-Forwarded-For": "9.9.9.9", "X-Real-IP": "9.9.9.9"}
    )
    assert blocked.status_code == 429
    assert 1 <= int(blocked.headers["retry-after"]) <= 60


@pytest.mark.parametrize("path", ["/auth/login", "/auth/password-reset/request"])
async def test_account_is_limited_across_addresses(client: AsyncClient, path: str) -> None:
    account = await register(client)
    body = {"company_slug": account.slug, "email": account.email}
    if path == "/auth/login":
        body["password"] = "yanlis-parola-123"
    statuses = []
    for n in range(6):
        async with client_from(f"10.0.0.{n + 1}") as other:
            statuses.append((await other.post(path, json=body)).status_code)
    assert statuses[:5] == [statuses[0]] * 5 and statuses[0] in (202, 401)
    assert statuses[5] == 429


async def test_ipv6_addresses_in_same_block_share_limit(client: AsyncClient) -> None:
    statuses = []
    for n in range(6):
        async with client_from(f"2001:db8::{n + 1}") as other:
            statuses.append((await login(other, "yok", f"u{n}@example.com")).status_code)
    assert statuses == [401] * 5 + [429]


async def test_api_limit_is_exact_under_concurrency_and_per_user(client: AsyncClient) -> None:
    admin = await register(client)
    other = await add_user(client, admin, "Analist")
    # add_user zaten admin adına bir istek saydırdı.
    responses = await asyncio.gather(
        *(client.get("/auth/me", headers=admin.headers) for _ in range(150))
    )
    codes = [response.status_code for response in responses]
    assert (codes.count(200), codes.count(429)) == (119, 31)
    assert (await client.get("/auth/me", headers=other.headers)).status_code == 200


async def test_forged_token_does_not_get_its_own_quota(client: AsyncClient) -> None:
    for n in range(120):
        await client.get("/auth/me", headers={"Authorization": f"Bearer sahte{n}"})
    blocked = await client.get("/auth/me", headers={"Authorization": "Bearer baska"})
    assert blocked.status_code == 429
    assert (await client.get("/health")).status_code == 200


async def test_window_slides(redis: Redis) -> None:
    assert [await hit("t", "a", 2, 300) for _ in range(3)] == [0, 0, 1]
    await asyncio.sleep(0.35)
    assert await hit("t", "a", 2, 300) == 0


async def test_redis_keys_hide_identity(client: AsyncClient, redis: Redis) -> None:
    account = await register(client)
    await login(client, account.slug, account.email)
    keys = b" ".join([key async for key in redis.scan_iter()]).decode()
    assert keys and account.email not in keys and "127.0.0.1" not in keys


async def test_redis_outage_blocks_auth_only(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = await register(client)
    broken = create_redis("redis://127.0.0.1:1/0")
    monkeypatch.setattr("app.core.rate_limit.get_redis", lambda: broken)
    assert (await login(client, account.slug, account.email)).status_code == 503
    assert (await client.get("/auth/me", headers=account.headers)).status_code == 200
    await broken.aclose()
