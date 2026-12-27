from collections.abc import Iterator
from concurrent.futures import Executor, ThreadPoolExecutor
from datetime import date, timedelta
from uuid import UUID

import numpy as np
import polars as pl
import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select

from app.database import tenant_session
from app.ml_engine.dataset import PRODUCT_SCHEMA, SALES_SCHEMA, SalesData, load_sales_data
from app.ml_engine.evaluation import MODELS, forecast_all, measure, monthly_accuracy, select_models
from app.ml_engine.forecasting import ForecastResult, run_forecast
from app.ml_engine.intervals import Spread, bounds, learn_limits
from app.ml_engine.models import global_model
from app.ml_engine.models.statistical import seasonal_average
from app.ml_engine.panel import HORIZON, Array, Panel, build_panel
from app.ml_engine.pipeline import prepare
from app.models import Forecast, ForecastModel, ForecastTotal
from app.services import forecast_service
from tests.auth_helpers import Account, register
from tests.import_helpers import get, upload
from tests.product_helpers import create_product

START = date(2024, 1, 1)
TODAY = date(2026, 1, 1)


@pytest.fixture(autouse=True)
def threads(monkeypatch: pytest.MonkeyPatch) -> None:
    """Testlerde süreç açmak yavaştır; sonuç aynıdır."""
    monkeypatch.setattr("app.ml_engine.forecasting.ProcessPoolExecutor", ThreadPoolExecutor)


@pytest.fixture
def executor() -> Iterator[Executor]:
    with ThreadPoolExecutor(4) as pool:
        yield pool


def data_from(series: dict[str, Array], extra: tuple[str, ...] = ()) -> SalesData:
    """Tüm seriler aynı gün biter; sıfırlar satış olarak yazılmaz."""
    longest = max(len(values) for values in series.values())
    rows = [
        (name, START + timedelta(days=longest - len(values) + day), float(amount))
        for name, values in series.items()
        for day, amount in enumerate(values)
        if amount > 0
    ]
    products = [(name, "k", "adet") for name in (*series, *extra)]
    return SalesData(
        sales=pl.DataFrame(rows, schema=SALES_SCHEMA, orient="row"),
        products=pl.DataFrame(products, schema=PRODUCT_SCHEMA, orient="row"),
        last_sale=max(row[1] for row in rows),
    )


def forecast(data: SalesData) -> ForecastResult:
    result = run_forecast(data, TODAY, workers=4)
    assert result is not None
    return result


def panel_of(data: SalesData) -> Panel:
    prepared = prepare(data, TODAY)
    assert prepared is not None
    return build_panel(prepared.features, prepared.end)


def weekly(days: int, seed: int, level: float = 20.0) -> Array:
    random = np.random.default_rng(seed)
    shape = np.array([1.0, 1.0, 1.0, 1.0, 1.5, 2.0, 0.5])[np.arange(days) % 7]
    return np.asarray(random.poisson(level * shape) + 1, dtype=np.float64)


def test_metrics_match_hand_calculation() -> None:
    actual = np.array([[0.0, 2.0, 4.0], [np.nan, 0.0, 0.0]])
    metrics = measure(actual, np.array([[1.0, 1.0, 4.0], [1.0, 1.0, 1.0]]))
    assert metrics.rmse == pytest.approx([(2 / 3) ** 0.5, 1.0])
    assert metrics.wape[0] == pytest.approx(2 / 6) and np.isnan(metrics.wape[1])
    assert metrics.mape[0] == pytest.approx(0.25) and np.isnan(metrics.mape[1])


def test_monthly_accuracy_compares_totals_not_days() -> None:
    actual = np.zeros((4, 90))
    actual[0, ::30] = 60  # ayda bir gün 60 adet
    actual[2, :] = 1
    actual[3, 30:] = np.nan  # yalnızca bir ay ölçülebildi
    actual[3, :30] = 2
    predicted = np.full((4, 90), 2.0)
    predicted[2] = 5
    predicted[3, :30] = 1.5
    predicted[3, 30:] = np.nan
    accuracy = monthly_accuracy(actual, predicted)
    assert accuracy[0] == 1
    assert np.isnan(accuracy[1])  # satış yok
    assert accuracy[2] == 0  # hata satıştan büyük
    assert accuracy[3] == pytest.approx(0.75)


def test_seasonal_average_continues_the_week() -> None:
    history = np.array([9.0, 9.0] + [1.0, 2, 3, 4, 5, 6, 7] * 4)
    assert seasonal_average(history)[:8].tolist() == [1, 2, 3, 4, 5, 6, 7, 1]
    assert seasonal_average(np.array([5.0, 6.0]))[:7].tolist() == [0, 0, 0, 0, 0, 5, 6]


def test_interval_limits() -> None:
    random = np.random.default_rng(1)
    actual = random.normal(100, 10, (400, HORIZON))
    predicted = np.full_like(actual, 100.0)
    spread = Spread(np.full(400, 10.0), np.zeros(400))
    limits = learn_limits(actual, predicted, spread)
    for span in (1, 7, 30, 90):  # bağımsız normal hatalarda sınır her sürede 1,96'dır
        assert limits[span] == pytest.approx((-1.96, 1.96), abs=0.35)
    low, high = bounds(np.array([5.0]), Spread(np.array([10.0]), np.zeros(1)), limits, 1)
    assert low[0] == 0 and high[0] > 20
    few = learn_limits(actual[:1], predicted[:1], Spread(np.full(1, 10.0), np.zeros(1)))
    assert few[90][0] <= -1.96 and few[90][1] >= 1.96  # tek örnek aralığı daraltmaz


def test_weekly_pattern_is_forecast() -> None:
    result = forecast(data_from({f"p{i}": weekly(330, i) for i in range(12)}))
    assert result.start == START + timedelta(days=330) and len(result.products) == 12
    truth = np.array([1.0, 1.0, 1.0, 1.0, 1.5, 2.0, 0.5])[(330 + np.arange(HORIZON)) % 7] * 20 + 1
    for product in result.products:
        assert np.mean(np.abs(product.daily.expected - truth)) < 4
        assert product.wape is not None and product.wape < 0.4 and not product.low_confidence
        for days, (low, expected, high) in product.totals.items():
            assert low < truth[:days].sum() < high
            assert expected == pytest.approx(product.daily.expected[:days].sum())
            assert (
                high - low < (product.daily.upper - product.daily.lower)[:days].sum() or days < 30
            )
    assert result.artifact is not None


def test_result_is_repeatable_and_model_survives_storage(executor: Executor) -> None:
    data = data_from({f"p{i}": weekly(200, i) for i in range(12)})
    first, second = forecast(data), forecast(data)
    for one, two in zip(first.products, second.products, strict=True):
        assert one.method == two.method
        assert np.array_equal(one.daily.expected, two.daily.expected)
    panel = panel_of(data_from({f"p{i}": weekly(200, i) for i in range(20)}))
    booster = global_model.train(panel)
    assert booster is not None
    restored = global_model.load(global_model.dump(booster))
    assert np.array_equal(
        global_model.predict(restored, panel), global_model.predict(booster, panel)
    )


def test_future_does_not_leak_into_the_past(executor: Executor) -> None:
    series = {f"p{i}": weekly(260, i) for i in range(20)}
    changed = {name: values.copy() for name, values in series.items()}
    for values in changed.values():
        values[200:] = 500
    results = []
    for version in (series, changed):
        past = panel_of(data_from(version)).until(200)
        assert global_model.train(past) is not None  # LightGBM de sınanıyor
        selection = select_models(past, executor)
        results.append((forecast_all(past, executor)[0], selection.model))
    assert np.array_equal(results[0][0], results[1][0], equal_nan=True)
    assert np.array_equal(results[0][1], results[1][1])


def test_best_model_is_selected_per_product(executor: Executor) -> None:
    random = np.random.default_rng(3)
    trend = np.arange(300) * 0.5 + random.normal(20, 1, 300)
    sparse = np.where(random.random(300) < 0.15, 6.0, 0.0)
    sparse[[0, -1]] = 6
    panel = panel_of(data_from({"trend": trend, "sparse": sparse}))
    selection = select_models(panel, executor)
    chosen = {
        name: MODELS[index] for name, index in zip(panel.product_ids, selection.model, strict=True)
    }
    assert chosen["trend"] == "ets"  # temel ölçü artışı izleyemez
    forecasts = forecast_all(panel, executor)[0]
    croston = forecasts[MODELS.index("croston"), panel.product_ids.index("sparse")]
    assert croston.mean() == pytest.approx(0.9, abs=0.45)
    assert np.isnan(forecasts[MODELS.index("croston"), panel.product_ids.index("trend")]).all()


def test_unusual_products() -> None:
    stopped = weekly(330, 1)
    stopped[150:] = 0
    series = {"steady": weekly(330, 2), "stopped": stopped, "month": weekly(40, 3)}
    series["new"] = weekly(10, 4)
    result = {item.product_id: item for item in forecast(data_from(series, ("unsold",))).products}
    assert set(result) == {"steady", "stopped", "month", "new", "unsold"}
    assert result["stopped"].totals[30][1] < 5
    assert (result["month"].method, result["month"].low_confidence) == ("baseline", True)
    for name in ("new", "unsold"):
        assert (result[name].method, result[name].low_confidence) == ("similar_category", True)
        assert result[name].rmse is None
    for item in result.values():
        for values in (item.daily.lower, item.daily.expected, item.daily.upper):
            assert values.shape == (HORIZON,) and np.isfinite(values).all() and (values >= 0).all()
        assert (item.daily.lower <= item.daily.expected).all()
        assert (item.daily.expected <= item.daily.upper).all()


async def _tenant(client: AsyncClient, user: Account) -> UUID:
    return UUID((await client.get("/auth/me", headers=user.headers)).json()["tenant_id"])


async def _add_sales(client: AsyncClient, user: Account, sku: str, days: int = 100) -> None:
    lines = [f"{sku};{START + timedelta(days=day)};{day % 7 + 1}" for day in range(days)]
    content = "sku;satis_tarihi;miktar\n" + "\n".join(lines)
    assert (await upload(client, user, "sales", content)).json()["created_count"] == days


@pytest.mark.anyio
async def test_forecasts_are_stored_replaced_and_isolated(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, other = await register(client), await register(client)
    product = await create_product(client, admin, sku="A", category="Kat")
    new = await create_product(client, admin, sku="B", category="Kat")
    litre = await create_product(client, admin, sku="C", unit="litre")
    await _add_sales(client, admin, "A")
    tenant = await _tenant(client, admin)
    version = await forecast_service.generate_forecasts(tenant, workers=2)

    detail = (await client.get(f"/products/{product}/forecast", headers=admin.headers)).json()
    assert (detail["model_version"], len(detail["daily"])) == (version, HORIZON)
    first_day = str(START + timedelta(days=100))
    assert detail["start_date"] == detail["daily"][0]["forecast_date"] == first_day
    week = sum(float(day["expected_demand"]) for day in detail["daily"][:7])
    assert [total["days"] for total in detail["totals"]] == [7, 30, 90]
    assert float(detail["totals"][0]["expected_demand"]) == pytest.approx(week, abs=0.01)
    assert detail["accuracy_30"] is None  # 100 günlük geçmiş ölçmeye yetmez
    listed = await get(client, admin, "/forecasts")
    assert {item["product_id"] for item in listed} == {product, new}
    page = (await client.get("/forecasts?limit=1", headers=admin.headers)).json()
    rest = await get(client, admin, f"/forecasts?cursor={page['next_cursor']}")
    assert len(rest) == 1 and rest[0] != page["items"][0]

    assert await get(client, other, "/forecasts") == []
    for user, target in ((other, product), (admin, litre)):
        response = await client.get(f"/products/{target}/forecast", headers=user.headers)
        assert response.status_code == 404
    assert (await client.get("/forecasts")).status_code == 401

    for _ in range(3):
        newest = await forecast_service.generate_forecasts(tenant, workers=2)
    async with tenant_session(tenant) as session:
        counts = [
            await session.scalar(select(func.count()).select_from(table))
            for table in (Forecast, ForecastTotal, ForecastModel)
        ]
        versions = set(await session.scalars(select(Forecast.model_version)))
    assert counts == [2 * HORIZON, 2, forecast_service.KEPT_VERSIONS] and versions == {newest}

    def fail(*_: object) -> None:
        raise RuntimeError

    monkeypatch.setattr("app.services.forecast_service._total_row", fail)
    with pytest.raises(Exception):  # noqa: B017
        await forecast_service.generate_forecasts(tenant, workers=2)
    after = (await client.get(f"/products/{product}/forecast", headers=admin.headers)).json()
    assert after["model_version"] == newest and len(after["daily"]) == HORIZON


@pytest.mark.anyio
async def test_no_sales_and_products_deleted_meanwhile(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await register(client)
    product = await create_product(client, admin, sku="A")
    tenant = await _tenant(client, admin)
    assert await forecast_service.generate_forecasts(tenant, workers=2) is None
    await _add_sales(client, admin, "A", 40)
    data = await load_sales_data(tenant)
    await client.delete(f"/products/{product}", headers=admin.headers)

    async def before_deletion(_: UUID) -> SalesData:
        return data

    monkeypatch.setattr("app.services.forecast_service.load_sales_data", before_deletion)
    assert await forecast_service.generate_forecasts(tenant, workers=2) is not None
    assert await get(client, admin, "/forecasts") == []
