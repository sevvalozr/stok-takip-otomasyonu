from collections.abc import AsyncIterator
from datetime import UTC, datetime, time
from uuid import UUID

import pytest
from alembic.config import Config
from httpx2 import AsyncClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.auth.tokens import decode_access_token
from app.database import tenant_session
from app.maintenance import RetentionSettings, purge, seconds_until
from tests.auth_helpers import register

pytestmark = pytest.mark.anyio
SETTINGS = RetentionSettings()
AGO = "now() - make_interval(days => :days)"


@pytest.fixture
async def owner(migrated: Config) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(migrated.attributes["url"], poolclass=NullPool)
    yield engine
    await engine.dispose()


async def _tenant(client: AsyncClient) -> UUID:
    account = await register(client)
    claims = decode_access_token(account.headers["Authorization"].removeprefix("Bearer "))
    assert claims is not None
    return claims.tid


async def _add_audit(owner: AsyncEngine, tenant: UUID, *days: int) -> None:
    async with tenant_session(tenant, owner) as session:
        for age in days:
            await session.execute(
                text(
                    "INSERT INTO audit_logs (id, tenant_id, ip_address, action, entity_type, "
                    "created_at) VALUES (gen_random_uuid(), :tenant, '203.0.113.7', :action, "
                    f"'test', {AGO})"
                ),
                {"tenant": tenant, "action": f"gun-{age}", "days": age},
            )


async def _audit(owner: AsyncEngine, tenant: UUID) -> dict[str, bool]:
    """Kalan kayıtlar ve IP adreslerinin durup durmadığı."""
    async with tenant_session(tenant, owner) as session:
        rows = await session.execute(
            text("SELECT action, ip_address IS NOT NULL FROM audit_logs WHERE entity_type = 'test'")
        )
        return {action: has_ip for action, has_ip in rows}


async def test_audit_retention(client: AsyncClient, owner: AsyncEngine) -> None:
    tenants = [await _tenant(client), await _tenant(client)]
    for tenant in tenants:
        await _add_audit(owner, tenant, 1, 179, 181, 729, 731)
    await purge(owner, SETTINGS)
    for tenant in tenants:
        assert await _audit(owner, tenant) == {
            "gun-1": True,
            "gun-179": True,
            "gun-181": False,
            "gun-729": False,
        }


async def test_sessions_and_notifications_retention(
    client: AsyncClient, owner: AsyncEngine
) -> None:
    tenant = await _tenant(client)
    async with tenant_session(tenant, owner) as session:
        for expired, revoked in ((29, None), (31, None), (-5, 31), (-5, 29)):
            await session.execute(
                text(
                    "INSERT INTO refresh_tokens (id, tenant_id, user_id, session_id, token_hash, "
                    "expires_at, revoked_at) SELECT gen_random_uuid(), tenant_id, id, "
                    "gen_random_uuid(), :hash, now() - make_interval(days => :expired), "
                    "now() - make_interval(days => CAST(:revoked AS int)) FROM users"
                ),
                {"hash": f"{tenant}{expired}{revoked}", "expired": expired, "revoked": revoked},
            )
        for age in (364, 366):
            await session.execute(
                text(
                    "INSERT INTO notifications (id, tenant_id, type, is_urgent, data, created_at) "
                    "VALUES (gen_random_uuid(), :tenant, 'forecast_completed', false, '{}', "
                    f"{AGO})"
                ),
                {"tenant": tenant, "days": age},
            )
    await purge(owner, SETTINGS)
    async with tenant_session(tenant, owner) as session:
        # Kayıt sırasında açılan oturum ile süresi dolmamış iki kayıt kalır
        assert await session.scalar(text("SELECT count(*) FROM refresh_tokens")) == 3
        assert await session.scalar(text("SELECT count(*) FROM notifications")) == 1


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM audit_logs WHERE action = 'gun-89'",
        "UPDATE audit_logs SET ip_address = NULL WHERE action = 'gun-89'",
        "UPDATE audit_logs SET action = 'x' WHERE action = 'gun-400'",
        "UPDATE audit_logs SET ip_address = NULL, action = 'x' WHERE action = 'gun-400'",
        "UPDATE audit_logs SET ip_address = '192.0.2.1' WHERE action = 'gun-400'",
        "TRUNCATE audit_logs",
    ],
)
async def test_even_owner_cannot_tamper_with_audit(
    client: AsyncClient, owner: AsyncEngine, statement: str
) -> None:
    tenant = await _tenant(client)
    await _add_audit(owner, tenant, 89, 400)
    with pytest.raises(DBAPIError, match="degistirilemez"):
        async with tenant_session(tenant, owner) as session:
            await session.execute(text(statement))


def test_retention_cannot_be_shorter_than_protection() -> None:
    with pytest.raises(ValidationError):
        RetentionSettings(retention_audit_days=89)


def test_seconds_until_next_run() -> None:
    assert seconds_until(datetime(2026, 1, 1, 3, 0, tzinfo=UTC), time(3, 30)) == 1800
    assert seconds_until(datetime(2026, 1, 1, 3, 30, tzinfo=UTC), time(3, 30)) == 86400
