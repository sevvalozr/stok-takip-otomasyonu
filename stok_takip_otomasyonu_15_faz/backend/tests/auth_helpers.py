from dataclasses import dataclass, field
from uuid import uuid4

from httpx2 import AsyncClient, Response

PASSWORD = "dogru-parola-123"


@dataclass
class Account:
    slug: str
    email: str
    access_token: str
    refresh_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


@dataclass
class Outbox:
    messages: list[tuple[str, str]] = field(default_factory=list)

    async def send(self, recipient: str, subject: str, body: str) -> None:
        self.messages.append((recipient, body))

    def last_token(self) -> str:
        return self.messages[-1][1].split("#token=")[1].split()[0]


def refresh_cookie(response: Response) -> str:
    return response.cookies["refresh_token"]


async def register(client: AsyncClient, email: str = "admin@example.com") -> Account:
    slug = f"firma-{uuid4().hex}"
    response = await client.post(
        "/auth/register",
        json={"company_name": "Firma", "company_slug": slug, "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    token = refresh_cookie(response)
    client.cookies.clear()
    return Account(slug, email, response.json()["access_token"], token)


async def login(client: AsyncClient, slug: str, email: str, password: str = PASSWORD) -> Response:
    response = await client.post(
        "/auth/login", json={"company_slug": slug, "email": email, "password": password}
    )
    client.cookies.clear()
    return response


async def refresh(client: AsyncClient, token: str) -> Response:
    response = await client.post("/auth/refresh", headers={"Cookie": f"refresh_token={token}"})
    client.cookies.clear()
    return response


async def add_user(client: AsyncClient, admin: Account, role: str) -> Account:
    email = f"{uuid4().hex}@example.com"
    response = await client.post(
        "/users", headers=admin.headers, json={"email": email, "password": PASSWORD, "role": role}
    )
    assert response.status_code == 201, response.text
    logged_in = await login(client, admin.slug, email)
    return Account(admin.slug, email, logged_in.json()["access_token"], refresh_cookie(logged_in))
