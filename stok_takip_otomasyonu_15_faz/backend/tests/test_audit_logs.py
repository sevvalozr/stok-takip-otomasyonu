from typing import Any

import pytest
from alembic.config import Config
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.auth.tokens import decode_access_token
from app.database import tenant_session
from tests.auth_helpers import PASSWORD, Account, Outbox, add_user, login, refresh_cookie, register
from tests.product_helpers import create_product, move

pytestmark = pytest.mark.anyio


async def audit(client: AsyncClient, admin: Account, **params: str) -> list[dict[str, Any]]:
    """Kayıtlar, eskiden yeniye."""
    query = {"limit": "100"} | params
    response = await client.get("/audit-logs", headers=admin.headers, params=query)
    assert response.status_code == 200, response.text
    logs: list[dict[str, Any]] = response.json()["items"]
    return logs[::-1]


async def test_product_and_stock_changes_are_recorded(client: AsyncClient) -> None:
    admin = await register(client)
    me = (await client.get("/auth/me", headers=admin.headers)).json()
    product_id = await create_product(client, admin, sku="A1", name="Kalem")
    url = f"/products/{product_id}"
    await client.patch(url, headers=admin.headers, json={"name": "Defter", "sku": "A1"})
    await client.patch(url, headers=admin.headers, json={"name": "Defter"})
    await move(client, admin, product_id, "GİRİŞ", 5)
    await move(client, admin, product_id, "SAYIM_FARKI", 0)
    await client.delete(url, headers=admin.headers)

    logs = await audit(client, admin, entity_id=product_id)
    assert [log["action"] for log in logs] == [
        "product.create",
        "product.update",
        "stock.movement",
        "stock.movement",
        "product.delete",
    ]
    assert {(log["user_id"], log["ip_address"]) for log in logs} == {(me["user_id"], "127.0.0.1")}
    created, updated, received, counted, deleted = logs
    assert created["old_value"] is None and created["new_value"]["sku"] == "A1"
    assert (updated["old_value"], updated["new_value"]) == ({"name": "Kalem"}, {"name": "Defter"})
    assert received["old_value"] == {"current_stock": "0.000"}
    assert received["new_value"] == {
        "current_stock": "5.000",
        "movement_type": "GİRİŞ",
        "quantity": "5",
    }
    assert counted["new_value"]["quantity"] == "-5.000"
    assert deleted["old_value"]["name"] == "Defter" and deleted["new_value"] is None


async def test_rejected_operations_leave_no_record(client: AsyncClient) -> None:
    admin = await register(client)
    product_id = await create_product(client, admin, sku="A1", min_stock_threshold=5)
    before = len(await audit(client, admin))
    assert (await move(client, admin, product_id, "ÇIKIŞ", 1)).status_code == 409
    duplicate = {"sku": "A1", "name": "x"}
    response = await client.post("/products", headers=admin.headers, json=duplicate)
    assert response.status_code == 409
    assert len(await audit(client, admin)) == before
    assert (await client.get("/notifications", headers=admin.headers)).json()["items"] == []


async def test_account_events_are_recorded_without_secrets(
    client: AsyncClient, outbox: Outbox
) -> None:
    admin = await register(client)
    user = await add_user(client, admin, "Analist")
    await login(client, admin.slug, user.email, "yanlis-parola-123")
    await login(client, admin.slug, "yok@example.com", "yanlis-parola-123")
    logout = {"Cookie": f"refresh_token={user.refresh_token}"}
    for _ in range(2):
        await client.post("/auth/logout", headers=logout)
    identity = {"company_slug": admin.slug, "email": user.email}
    await client.post("/auth/password-reset/request", json=identity)
    reset_token = outbox.last_token()
    new_password = "yepyeni-parola-456"
    confirm = {"token": reset_token, "new_password": new_password}
    response = await client.post("/auth/password-reset/confirm", json=confirm)
    assert response.status_code == 204

    logs = await audit(client, admin)
    assert [log["action"] for log in logs] == [
        "tenant.register",
        "user.create",
        "auth.login",
        "auth.login_failed",
        "auth.logout",
        "auth.password_reset",
    ]
    assert logs[1]["new_value"] == {"email": user.email, "role": "Analist"}
    assert all(log["user_id"] and log["ip_address"] == "127.0.0.1" for log in logs)
    dump = str(logs)
    secrets = [PASSWORD, "yanlis-parola-123", new_password, "$argon2", reset_token]
    secrets += [user.refresh_token, admin.refresh_token, user.access_token]
    assert not [secret for secret in secrets if secret in dump]


async def test_filters(client: AsyncClient) -> None:
    admin = await register(client)
    editor = await add_user(client, admin, "Depo_Sorumlusu")
    await create_product(client, admin)
    await create_product(client, editor)
    editor_id = (await client.get("/auth/me", headers=editor.headers)).json()["user_id"]
    created = await audit(client, admin, action="product.create")
    assert len(created) == 2
    by_editor = await audit(client, admin, action="product.create", user_id=editor_id)
    assert by_editor == created[1:]
    since = await audit(client, admin, date_from=created[1]["created_at"])
    until = await audit(client, admin, date_to=created[1]["created_at"])
    assert since == created[1:]
    assert until[-1] == created[0]
    naive = await client.get("/audit-logs?date_from=2026-01-01T00:00:00", headers=admin.headers)
    assert naive.status_code == 422


@pytest.mark.parametrize("role", ["Depo_Sorumlusu", "Analist"])
async def test_only_admin_reads_own_tenant_logs(client: AsyncClient, role: str) -> None:
    admin, other = await register(client), await register(client)
    user = await add_user(client, admin, role)
    assert (await client.get("/audit-logs", headers=user.headers)).status_code == 403
    assert (await client.get("/audit-logs")).status_code == 401
    assert [log["action"] for log in await audit(client, other)] == ["tenant.register"]


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"],
)
async def test_table_owner_cannot_change_logs(
    client: AsyncClient, migrated: Config, statement: str
) -> None:
    claims = decode_access_token((await register(client)).access_token)
    assert claims is not None
    owner = create_async_engine(migrated.attributes["url"])
    with pytest.raises(DBAPIError, match="audit_logs kayitlari degistirilemez"):
        async with tenant_session(claims.tid, owner) as session:
            assert await session.scalar(text("SELECT current_user")) == "stok_owner"
            await session.execute(text(statement))
    await owner.dispose()


async def test_failed_login_is_recorded_for_real_password_check(client: AsyncClient) -> None:
    admin = await register(client)
    failed = await login(client, admin.slug, admin.email, "yanlis-parola-123")
    assert failed.status_code == 401
    succeeded = await login(client, admin.slug, admin.email)
    assert refresh_cookie(succeeded)
    actions = [log["action"] for log in await audit(client, admin)]
    assert actions == ["tenant.register", "auth.login_failed", "auth.login"]
