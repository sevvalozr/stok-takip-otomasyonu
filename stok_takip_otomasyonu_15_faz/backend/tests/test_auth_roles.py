import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import PASSWORD, add_user, login, register

pytestmark = pytest.mark.anyio

NEW_USER = {"email": "yeni@example.com", "password": PASSWORD, "role": "Admin"}


@pytest.mark.parametrize("role", ["Depo_Sorumlusu", "Analist"])
async def test_non_admin_gets_403(client: AsyncClient, role: str) -> None:
    user = await add_user(client, await register(client), role)
    me = await client.get("/auth/me", headers=user.headers)
    assert me.json()["role"] == role
    assert (await client.get("/users", headers=user.headers)).status_code == 403
    created = await client.post("/users", headers=user.headers, json=NEW_USER)
    assert created.status_code == 403


async def test_anonymous_gets_401(client: AsyncClient) -> None:
    assert (await client.get("/users")).status_code == 401
    assert (await client.post("/users", json=NEW_USER)).status_code == 401


async def test_admin_sees_only_own_tenant_users(client: AsyncClient) -> None:
    first, second = await register(client), await register(client, "diger@example.com")
    user = await add_user(client, first, "Analist")
    listed = await client.get("/users", headers=first.headers)
    assert [u["email"] for u in listed.json()] == [first.email, user.email]
    assert "password" not in listed.text
    listed = await client.get("/users", headers=second.headers)
    assert [u["email"] for u in listed.json()] == [second.email]


async def test_duplicate_email_and_unknown_role(client: AsyncClient) -> None:
    admin = await register(client)
    duplicate = NEW_USER | {"email": admin.email.upper()}
    response = await client.post("/users", headers=admin.headers, json=duplicate)
    assert response.status_code == 409
    unknown = NEW_USER | {"role": "Patron"}
    response = await client.post("/users", headers=admin.headers, json=unknown)
    assert response.status_code == 422


async def test_same_email_in_two_tenants_has_separate_passwords(client: AsyncClient) -> None:
    first, second = await register(client), await register(client)
    body = {"email": "ortak@example.com", "role": "Analist"}
    for admin, password in ((first, "birinci-parola-1"), (second, "ikinci-parola-22")):
        created = await client.post(
            "/users", headers=admin.headers, json=body | {"password": password}
        )
        assert created.status_code == 201
    email = body["email"]
    assert (await login(client, first.slug, email, "birinci-parola-1")).status_code == 200
    assert (await login(client, second.slug, email, "birinci-parola-1")).status_code == 401
