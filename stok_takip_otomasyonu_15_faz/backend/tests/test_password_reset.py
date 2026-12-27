from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from app.auth.tokens import parse_opaque_token
from app.database import tenant_session
from app.models import PasswordResetToken
from tests.auth_helpers import Account, Outbox, login, refresh, register

pytestmark = pytest.mark.anyio

NEW_PASSWORD = "yepyeni-parola-456"


async def request_reset(client: AsyncClient, slug: str, email: str) -> Response:
    return await client.post(
        "/auth/password-reset/request", json={"company_slug": slug, "email": email}
    )


async def confirm(client: AsyncClient, token: str, password: str = NEW_PASSWORD) -> int:
    response = await client.post(
        "/auth/password-reset/confirm", json={"token": token, "new_password": password}
    )
    return response.status_code


async def reset_token(client: AsyncClient, outbox: Outbox, account: Account) -> str:
    await request_reset(client, account.slug, account.email)
    return outbox.last_token()


async def test_reset_changes_password_and_closes_sessions(
    client: AsyncClient, outbox: Outbox
) -> None:
    account = await register(client)
    earlier_token = await reset_token(client, outbox, account)
    token = await reset_token(client, outbox, account)
    assert await confirm(client, token) == 204

    assert (await login(client, account.slug, account.email)).status_code == 401
    assert (await login(client, account.slug, account.email, NEW_PASSWORD)).status_code == 200
    assert (await client.get("/auth/me", headers=account.headers)).status_code == 401
    assert (await refresh(client, account.refresh_token)).status_code == 401
    assert await confirm(client, token) == 400
    assert await confirm(client, earlier_token) == 400


async def test_request_does_not_reveal_accounts(client: AsyncClient, outbox: Outbox) -> None:
    account = await register(client)
    responses = [
        await request_reset(client, account.slug, account.email),
        await request_reset(client, account.slug, "yok@example.com"),
        await request_reset(client, "olmayan-firma", account.email),
    ]
    assert {(r.status_code, r.text) for r in responses} == {(202, responses[0].text)}
    assert [recipient for recipient, _ in outbox.messages] == [account.email]


async def test_expired_or_invalid_token_is_rejected(
    client: AsyncClient, outbox: Outbox, api_engine: AsyncEngine
) -> None:
    account = await register(client)
    token = await reset_token(client, outbox, account)
    parsed = parse_opaque_token(token)
    assert parsed
    async with tenant_session(parsed.tenant_id, api_engine) as session:
        assert await session.scalar(select(PasswordResetToken.token_hash)) == parsed.token_hash
        assert parsed.token_hash not in token
        await session.execute(update(PasswordResetToken).values(expires_at=datetime.now(UTC)))
    assert await confirm(client, token) == 400
    assert await confirm(client, "bozuk") == 400
    assert await confirm(client, token, "kisa") == 422
