import asyncio
import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import numpy as np
import pytest
from httpx2 import AsyncClient

from app.database import find_tenant_id, tenant_session
from app.models import Forecast, ForecastTotal
from app.services.reorder import Costs, Item, Order, plan_order
from tests import scenario_cases
from tests.auth_helpers import Account, add_user, register
from tests.import_helpers import upload
from tests.product_helpers import create_product, move

NO_COSTS = Costs(None, 0.2)
# Günde 10 adet satılan, 7 günde gelen ürün
ITEM = Item(
    stock=300,
    daily_demand=np.full(90, 10.0),
    elapsed_days=0,
    lead_time_days=7,
    safety_stock=20,
    rmse=4,
    unit_cost=None,
    whole_units=True,
)


def _plan(costs: Costs = NO_COSTS, **changes: object) -> Order:
    order = plan_order(replace(ITEM, **changes), costs)  # type: ignore[arg-type]
    assert order is not None
    return order


def test_order_waits_until_the_reorder_point() -> None:
    # Sipariş noktası 7*10+20=90; 300 stok 21 günde 90'a iner, 30. günün sonunda biter
    order = _plan()
    assert (order.in_days, order.stock_at_order, order.reorder_point) == (21, 90, 90)
    assert (order.quantity, order.uses_eoq, order.stockout_in_days) == (300, False, 29)


def test_urgent_order_also_closes_the_gap() -> None:
    order = _plan(stock=50)
    assert (order.in_days, order.quantity, order.stockout_in_days) == (0, 340, 4)
    empty = _plan(stock=0)
    assert (empty.in_days, empty.quantity, empty.stockout_in_days) == (0, 390, 0)


def test_economic_quantity() -> None:
    # √(2 × 3650 × 50 / (0,2 × 10)) = 427,2
    assert _plan(Costs(50, 0.2), unit_cost=10).quantity == 428
    assert _plan(Costs(50, 0.2), unit_cost=10, whole_units=False).quantity == 427.201
    # Formül 13.509 derdi; bir yıllık talep aşılmaz
    assert _plan(Costs(50, 0.2), unit_cost=0.01).quantity == 3650
    assert not _plan(Costs(50, 0.2), unit_cost=None).uses_eoq
    assert not _plan(NO_COSTS, unit_cost=10).uses_eoq


def test_safety_stock_is_calculated_when_missing() -> None:
    assert _plan(safety_stock=0, lead_time_days=9).safety_stock == pytest.approx(1.65 * 4 * 3)
    unknown_error = _plan(safety_stock=0, lead_time_days=9, rmse=None)
    assert unknown_error.safety_stock == pytest.approx(1.65 * 10**0.5 * 3)


def test_lead_time_beyond_the_forecast() -> None:
    # 2000 - 20 = 1980 adet 198 günde satılır; sipariş 120 gün önce
    order = _plan(stock=2000, lead_time_days=120)
    assert (order.in_days, order.lead_time_demand) == (78, 1200)
    assert plan_order(replace(ITEM, stock=5000), NO_COSTS) is None


def test_past_forecast_days_are_skipped() -> None:
    daily = np.concatenate([np.full(10, 100.0), np.full(80, 10.0)])
    assert _plan(daily_demand=daily, elapsed_days=10).in_days == 21
    assert _plan(elapsed_days=200).in_days == 21


def test_products_without_demand() -> None:
    idle = replace(ITEM, daily_demand=np.zeros(90), rmse=0)
    assert plan_order(idle, NO_COSTS) is None
    assert plan_order(replace(idle, stock=0, safety_stock=0), NO_COSTS) is None
    below_safety = plan_order(replace(idle, stock=15), Costs(50, 0.2))
    assert below_safety is not None
    assert (below_safety.in_days, below_safety.quantity) == (0, 5)


async def _add_forecast(user: Account, product: str, start: date, daily: int) -> None:
    tenant = await find_tenant_id(user.slug)
    assert tenant
    owned = {"tenant_id": tenant, "product_id": UUID(product), "model_version": "t"}
    amount = Decimal(daily)
    async with tenant_session(tenant) as session:
        session.add(
            ForecastTotal(
                **owned,
                start_date=start,
                method="ets",
                low_confidence=False,
                rmse=0.0,
                **{
                    f"{bound}_{days}": amount * days
                    for bound in ("lower", "expected", "upper")
                    for days in (7, 30, 90)
                },
            )
        )
        session.add_all(
            Forecast(
                **owned,
                forecast_date=start + timedelta(days=day),
                lower_bound=amount,
                expected_demand=amount,
                upper_bound=amount,
            )
            for day in range(90)
        )


@pytest.mark.anyio
async def test_recommendations_api(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    today = date(2026, 3, 1)
    monkeypatch.setattr("app.services.recommendation_service.today", lambda: today)
    admin, other = await register(client), await register(client)
    analyst = await add_user(client, admin, "Analist")
    later = await create_product(client, admin, sku="A", safety_stock=20)
    urgent = await create_product(
        client, admin, sku="B", unit="kg", lead_time_days=3, unit_cost="10.00"
    )
    await create_product(client, admin, sku="TAHMINSIZ")
    await move(client, admin, later, "GİRİŞ", 300)
    await _add_forecast(admin, later, today, 10)
    await _add_forecast(admin, urgent, today - timedelta(days=15), 10)

    path = "/recommendations"
    items = (await client.get(path, headers=analyst.headers)).json()["items"]
    assert [item["product_id"] for item in items] == [urgent, later]
    assert (items[0]["order_date"], items[1]["order_date"]) == ("2026-03-01", "2026-03-22")
    assert (items[0]["lead_time_days"], items[0]["lead_time_is_default"]) == (3, False)
    assert (items[1]["lead_time_days"], items[1]["lead_time_is_default"]) == (7, True)
    assert [item["forecast_is_stale"] for item in items] == [True, False]
    assert (items[1]["quantity"], items[1]["quantity_method"]) == ("300.000", "thirty_days")

    page = (await client.get(f"{path}?limit=1", headers=admin.headers)).json()
    rest = await client.get(f"{path}?limit=1&cursor={page['next_cursor']}", headers=admin.headers)
    assert [item["product_id"] for item in rest.json()["items"]] == [later]
    assert rest.json()["next_cursor"] is None
    assert (await client.get(f"{path}?cursor=x", headers=admin.headers)).status_code == 422
    assert (await client.get(path, headers=other.headers)).json()["items"] == []
    assert (await client.get(path)).status_code == 401

    settings = {"lead_time_days": 10, "order_cost": "50.00", "holding_rate": "0.2"}
    url = f"{path}/settings"
    assert (await client.put(url, headers=analyst.headers, json=settings)).status_code == 403
    for invalid in ({"lead_time_days": 366}, {"holding_rate": 0}, {"order_cost": -1}):
        response = await client.put(url, headers=admin.headers, json=invalid)
        assert response.status_code == 422
    for _ in range(2):
        assert (await client.put(url, headers=admin.headers, json=settings)).status_code == 200
    assert (await client.get(url, headers=analyst.headers)).json()["lead_time_days"] == 10
    assert (await client.get(url, headers=other.headers)).json()["lead_time_days"] == 7
    logs = await client.get("/audit-logs?action=reorder_settings.update", headers=admin.headers)
    assert len(logs.json()["items"]) == 1

    # Ayar ve stok değişikliği hemen yansır
    await move(client, admin, later, "ÇIKIŞ", 200)
    items = (await client.get(path, headers=admin.headers)).json()["items"]
    by_product = {item["product_id"]: item for item in items}
    assert by_product[later]["order_date"] == "2026-03-01"
    assert by_product[urgent]["quantity_method"] == "eoq"


@pytest.mark.anyio
async def test_new_product_fields_are_imported_and_cleared(client: AsyncClient) -> None:
    admin = await register(client)
    header = "sku;ad;teslim_suresi;birim_maliyet\n"
    body = f"{header}A;Kalem;12;8,50\nB;Silgi;;\nC;Defter;366;1\nD;Kitap;1;0\n"
    response = await upload(client, admin, "products", body)
    assert (response.json()["created_count"], response.json()["error_count"]) == (2, 2)
    products = (await client.get("/products", headers=admin.headers)).json()["items"]
    fields = {item["sku"]: (item["lead_time_days"], item["unit_cost"]) for item in products}
    assert fields == {"A": (12, "8.50"), "B": (None, None)}

    # Boş hücre değeri silmez; dolu hücre günceller
    await upload(client, admin, "products", f"{header}A;;;9\nB;;5;\n")
    products = (await client.get("/products", headers=admin.headers)).json()["items"]
    fields = {item["sku"]: (item["lead_time_days"], item["unit_cost"]) for item in products}
    assert fields == {"A": (12, "9.00"), "B": (5, None)}
    target = next(item["id"] for item in products if item["sku"] == "A")
    cleared = await client.patch(
        f"/products/{target}", headers=admin.headers, json={"lead_time_days": None}
    )
    assert cleared.json()["lead_time_days"] is None


@pytest.mark.anyio
async def test_saving_forecasts_does_not_block_stock_movements(client: AsyncClient) -> None:
    admin = await register(client)
    product = await create_product(client, admin, sku="A")
    tenant = await find_tenant_id(admin.slug)
    assert tenant
    async with tenant_session(tenant) as session:
        session.add(
            Forecast(
                tenant_id=tenant,
                product_id=UUID(product),
                model_version="t",
                forecast_date=date(2026, 1, 1),
                lower_bound=Decimal(1),
                expected_demand=Decimal(1),
                upper_bound=Decimal(1),
            )
        )
        await session.flush()  # kayıt sürüyor: yabancı anahtar ürünü kilitledi
        async with asyncio.timeout(5):
            assert (await move(client, admin, product, "GİRİŞ", 5)).status_code == 201
            imported = await upload(client, admin, "products", "sku;ad\nA;Yeni ad\n")
            assert imported.json()["updated_count"] == 1


@pytest.mark.anyio
async def test_product_reorder_matches_the_list(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = date(2026, 3, 1)
    monkeypatch.setattr("app.services.recommendation_service.today", lambda: day)
    admin, other = await register(client), await register(client)
    soon = await create_product(client, admin, sku="A", lead_time_days=3)
    plenty = await create_product(client, admin, sku="B", safety_stock=20)
    without = await create_product(client, admin, sku="C")
    await move(client, admin, soon, "GİRİŞ", 105)
    await move(client, admin, plenty, "GİRİŞ", 5000)
    for product in (soon, plenty):
        await _add_forecast(admin, product, day - timedelta(days=2), 10)

    path = "/products/{}/reorder"
    body = (await client.get(path.format(soon), headers=admin.headers)).json()
    listed = (await client.get("/recommendations", headers=admin.headers)).json()["items"]
    assert [item["product_id"] for item in listed] == [soon]
    assert body["order"] == {key: listed[0][key] for key in ("order_date", "quantity")}
    assert body["stockout_date"] == listed[0]["stockout_date"] == "2026-03-11"
    assert (body["today"], body["forecast_start_date"]) == ("2026-03-01", "2026-02-27")
    assert (body["lead_time_days"], body["lead_time_is_default"]) == (3, False)

    # Sipariş 90 günden uzaksa da tükenme tarihi bilinir: 5000 / 10 = 500 gün
    far = (await client.get(path.format(plenty), headers=admin.headers)).json()
    assert (far["order"], far["safety_stock"], far["lead_time_is_default"]) == (None, 20, True)
    assert far["stockout_date"] == str(day + timedelta(days=499))
    assert (await client.get(path.format(without), headers=admin.headers)).status_code == 404
    assert (await client.get(path.format(soon), headers=other.headers)).status_code == 404
    assert (await client.get(path.format(soon))).status_code == 401


def test_frontend_scenario_cases_are_current() -> None:
    """Hesap değiştiyse arayüzdeki karşılığı da değişmeli (bkz. tests/scenario_cases.py)."""
    assert json.loads(scenario_cases.PATH.read_text(encoding="utf-8")) == scenario_cases.build()
