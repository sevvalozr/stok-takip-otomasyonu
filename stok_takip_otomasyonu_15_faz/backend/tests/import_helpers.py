import io
from typing import Any

from httpx2 import AsyncClient, Response
from openpyxl import Workbook

from tests.auth_helpers import Account


async def upload(
    client: AsyncClient,
    user: Account,
    kind: str,
    content: str | bytes,
    *,
    name: str = "dosya.csv",
    dry_run: bool = False,
) -> Response:
    data = content.encode() if isinstance(content, str) else content
    return await client.post(
        f"/imports/{kind}?dry_run={str(dry_run).lower()}",
        headers=user.headers,
        files={"file": (name, data)},
    )


async def get(client: AsyncClient, user: Account, path: str) -> list[dict[str, Any]]:
    response = await client.get(path, headers=user.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    result: list[dict[str, Any]] = body["items"] if isinstance(body, dict) else body
    return result


def xlsx(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    assert workbook.active
    for row in rows:
        workbook.active.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
