from datetime import date, timedelta

import pytest
from httpx2 import AsyncClient

from tests.auth_helpers import register
from tests.import_helpers import upload
from tests.product_helpers import create_product

START = date(2026, 1, 5)


@pytest.mark.anyio
async def test_sales_history_api(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    admin, other = await register(client), await register(client)
    product = await create_product(client, admin, sku="A")
    unsold = await create_product(client, admin, sku="B")
    path = f"/products/{product}/sales-history"
    empty = await client.get(path, headers=admin.headers)
    assert empty.json() == {"days": []}

    last = START + timedelta(days=59)
    sales = {START + timedelta(days=day): 10 for day in range(60) if day != 57}
    sales[last - timedelta(days=5)] = 500
    lines = [f"A;{day};{amount}" for day, amount in sales.items()]
    # Aynı günün ikinci satışı toplanır; son gün diğer üründen gelir ve satışsız sayılır
    lines += [f"A;{last};3", f"B;{last + timedelta(days=1)};1"]
    await upload(client, admin, "sales", "sku;satis_tarihi;miktar\n" + "\n".join(lines))
    days = (await client.get(path, headers=admin.headers)).json()["days"]
    assert (days[0]["day"], len(days)) == (str(START), 61)
    assert [day["quantity"] for day in days[-4:]] == ["0.000", "10.000", "13.000", "0.000"]
    # Üst sınır: Q3 + 3 × (Q3 / 4) = 17,5
    marked = [(day["quantity"], day["usual_limit"]) for day in days if day["usual_limit"]]
    assert marked == [("500.000", "17.500")]
    short = (await client.get(f"{path}?days=30", headers=admin.headers)).json()["days"]
    assert short == days[-30:]

    # Bugünkü satışlar gün bitmeden gösterilmez
    monkeypatch.setattr("app.services.history_service.today", lambda: last)
    assert (await client.get(path, headers=admin.headers)).json()["days"][-1]["day"] == str(
        last - timedelta(days=1)
    )
    response = await client.get(f"/products/{unsold}/sales-history", headers=admin.headers)
    assert response.json() == {"days": []}
    assert (await client.get(path, headers=other.headers)).status_code == 404
    assert (await client.get(path)).status_code == 401
    assert (await client.get(f"{path}?days=5000", headers=admin.headers)).status_code == 422
