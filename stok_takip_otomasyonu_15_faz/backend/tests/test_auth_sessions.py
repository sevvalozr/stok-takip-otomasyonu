import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from httpx2 import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from app.auth.sessions import REUSE_TOLERANCE
from app.auth.tokens import decode_access_token, parse_opaque_token
from app.core.config import get_settings
from app.database import find_tenant_id, tenant_session
from app.models import RefreshToken, Tenant, User
from tests.auth_helpers import PASSWORD, Account, login, refresh, refresh_cookie, register

pytestmark = pytest.mark.anyio


async def me_status(client: AsyncClient, token: str) -> int:
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    return response.status_code


async def test_register_login_and_me(client: AsyncClient) -> None:
    account = await register(client, "Admin@Example.com")
    response = await login(client, account.slug, "ADMIN@example.com")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"

    token = response.json()["access_token"]
    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert (me.json()["email"], me.json()["role"]) == ("admin@example.com", "Admin")


async def test_refresh_cookie_flags(client: AsyncClient) -> None:
    account = await register(client)
    response = await login(client, account.slug, account.email)
    flags = {part.strip().lower() for part in response.headers["set-cookie"].split(";")[1:]}
    assert {"httponly", "secure", "samesite=strict", "path=/auth"} <= flags
    assert refresh_cookie(response) not in response.text


async def test_login_failures_are_indistinguishable(client: AsyncClient) -> None:
    account = await register(client)
    responses = [
        await login(client, account.slug, account.email, "yanlis-parola-123"),
        await login(client, account.slug, "yok@example.com"),
        await login(client, "olmayan-firma", account.email),
    ]
    assert [r.status_code for r in responses] == [401, 401, 401]
    assert len({r.text for r in responses}) == 1


async def test_duplicate_company_slug_is_rejected(client: AsyncClient) -> None:
    account = await register(client)
    body = {"company_name": "Başka", "company_slug": account.slug}
    body |= {"email": "x@example.com", "password": PASSWORD}
    assert (await client.post("/auth/register", json=body)).status_code == 409


async def test_short_password_is_rejected(client: AsyncClient) -> None:
    body = {"company_name": "Firma", "company_slug": f"f-{uuid4().hex}"}
    body |= {"email": "x@example.com", "password": "kisa"}
    assert (await client.post("/auth/register", json=body)).status_code == 422


async def _pass_time(account: Account) -> None:
    """Kullanılmış token'ları tolerans süresinden eski yapar."""
    tenant = await find_tenant_id(account.slug)
    assert tenant
    async with tenant_session(tenant) as session:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.used_at.is_not(None))
            .values(used_at=RefreshToken.used_at - REUSE_TOLERANCE)
        )


async def test_rotation_and_reuse_revokes_session(client: AsyncClient) -> None:
    account = await register(client)
    other_session = refresh_cookie(await login(client, account.slug, account.email))

    rotated = await refresh(client, account.refresh_token)
    assert rotated.status_code == 200
    new_access, new_refresh = rotated.json()["access_token"], refresh_cookie(rotated)
    assert new_refresh != account.refresh_token
    assert await me_status(client, new_access) == 200

    await _pass_time(account)
    # Çalınmış (kullanılmış) token gelince zincirin geçerli token'ı da iptal olur.
    assert (await refresh(client, account.refresh_token)).status_code == 401
    assert (await refresh(client, new_refresh)).status_code == 401
    assert await me_status(client, new_access) == 401
    assert (await refresh(client, other_session)).status_code == 200


async def test_lost_response_can_be_retried_but_theft_is_still_detected(
    client: AsyncClient,
) -> None:
    account = await register(client)
    first = refresh_cookie(await refresh(client, account.refresh_token))
    # Yanıt sayfaya ulaşmadı: tarayıcı aynı token'ı yeniden gönderir
    second = refresh_cookie(await refresh(client, account.refresh_token))
    third = refresh_cookie(await refresh(client, second))
    # Zincir ikiye bölünmez: ilk yanıtın token'ı elindeyse o kişi oturumu iptal ettirir
    await _pass_time(account)
    assert (await refresh(client, first)).status_code == 401
    assert (await refresh(client, third)).status_code == 401


async def test_concurrent_refresh_leaves_one_valid_token(client: AsyncClient) -> None:
    account = await register(client)
    results = await asyncio.gather(*(refresh(client, account.refresh_token) for _ in range(5)))
    assert [response.status_code for response in results] == [200] * 5
    tenant = await find_tenant_id(account.slug)
    assert tenant
    async with tenant_session(tenant) as session:
        unused = await session.scalars(select(RefreshToken).where(RefreshToken.used_at.is_(None)))
        assert len(unused.all()) == 1


async def test_logout_revokes_session_immediately(client: AsyncClient) -> None:
    account = await register(client)
    response = await client.post(
        "/auth/logout", headers={"Cookie": f"refresh_token={account.refresh_token}"}
    )
    assert response.status_code == 204
    assert 'refresh_token=""' in response.headers["set-cookie"]
    assert await me_status(client, account.access_token) == 401
    assert (await refresh(client, account.refresh_token)).status_code == 401


async def test_expired_refresh_token_is_rejected(
    client: AsyncClient, api_engine: AsyncEngine
) -> None:
    account = await register(client)
    parsed = parse_opaque_token(account.refresh_token)
    assert parsed
    async with tenant_session(parsed.tenant_id, api_engine) as session:
        await session.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))
    assert (await refresh(client, account.refresh_token)).status_code == 401


@pytest.mark.parametrize(
    "token",
    ["", "x", "a.b", f"{uuid4().hex}.", f"{uuid4().hex}.sahte"],
    ids=lambda value: f"uzunluk-{len(value)}",
)
async def test_malformed_refresh_token_is_rejected(client: AsyncClient, token: str) -> None:
    assert (await refresh(client, token)).status_code == 401


def forge(account: Account, key: str | None = None, **changes: object) -> str:
    secret = get_settings().jwt_secret_key.get_secret_value()
    payload = jwt.decode(account.access_token, options={"verify_signature": False}) | changes
    return jwt.encode(payload, key or secret, algorithm="HS256")


async def test_tampered_access_tokens_are_rejected(client: AsyncClient) -> None:
    account, other = await register(client), await register(client)
    other_claims = decode_access_token(other.access_token)
    assert other_claims
    payload = jwt.decode(account.access_token, options={"verify_signature": False})

    assert await me_status(client, forge(account)) == 200
    rejected = {
        "imza": forge(account, key="x" * 32),
        "alg none": jwt.encode(payload, "", algorithm="none"),
        "alg HS512": jwt.encode(
            payload, get_settings().jwt_secret_key.get_secret_value(), algorithm="HS512"
        ),
        "süre": forge(account, exp=datetime.now(UTC) - timedelta(seconds=1)),
        "tür": forge(account, typ="refresh"),
        "yayıncı": forge(account, iss="baska"),
        "firma": forge(account, tid=str(other_claims.tid)),
        "oturum": forge(account, sid=str(other_claims.sid)),
        "bozuk": "bozuk",
    }
    statuses = {name: await me_status(client, token) for name, token in rejected.items()}
    assert statuses == dict.fromkeys(rejected, 401)


@pytest.mark.parametrize("model", [User, Tenant])
async def test_deactivation_takes_effect_immediately(
    client: AsyncClient, api_engine: AsyncEngine, model: type[User] | type[Tenant]
) -> None:
    account = await register(client)
    tenant_id = await find_tenant_id(account.slug)
    assert tenant_id
    async with tenant_session(tenant_id, api_engine) as session:
        await session.execute(update(model).values(is_active=False))
    assert await me_status(client, account.access_token) == 401
    assert (await refresh(client, account.refresh_token)).status_code == 401
    assert (await login(client, account.slug, account.email)).status_code == 401


async def test_secrets_are_not_stored_in_plain_text(
    client: AsyncClient, api_engine: AsyncEngine
) -> None:
    account = await register(client)
    tenant_id = await find_tenant_id(account.slug)
    assert tenant_id
    async with tenant_session(tenant_id, api_engine) as session:
        password_hash = await session.scalar(select(User.password_hash))
        token_hash = await session.scalar(select(RefreshToken.token_hash))
    assert password_hash and password_hash.startswith("$argon2id$")
    assert token_hash and token_hash not in account.refresh_token
