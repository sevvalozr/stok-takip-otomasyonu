from datetime import date, timedelta
from uuid import UUID

import polars as pl
import pytest
from httpx2 import AsyncClient

from app.ml_engine.calendar import build_calendar, series_end
from app.ml_engine.dataset import PRODUCT_SCHEMA, SALES_SCHEMA, SalesData, load_sales_data
from app.ml_engine.pipeline import PreparedData, prepare
from app.ml_engine.preprocessing import build_daily_series, mark_outliers
from tests.auth_helpers import register
from tests.import_helpers import upload
from tests.product_helpers import create_product

START = date(2025, 1, 6)  # pazartesi; sonraki ilk tatil 30 Mart
TODAY = date(2026, 1, 1)
Sale = tuple[str, int, float]


def sales_frame(rows: list[Sale]) -> pl.DataFrame:
    """(ürün, START'tan kaç gün sonra, miktar)"""
    days = [(product, START + timedelta(days=day), amount) for product, day, amount in rows]
    return pl.DataFrame(days, schema=SALES_SCHEMA, orient="row")


def run(
    rows: list[Sale], products: list[tuple[str, str | None, str]] | None = None
) -> PreparedData:
    sales = sales_frame(rows)
    last_sale = max(START + timedelta(days=day) for _, day, _ in rows)
    catalog = pl.DataFrame(products or [], schema=PRODUCT_SCHEMA, orient="row")
    prepared = prepare(SalesData(sales, catalog, last_sale), TODAY)
    assert prepared is not None
    return prepared


def outlier_days(rows: list[Sale]) -> list[int]:
    marked = run(rows).features.filter("is_outlier")
    return [(day - START).days for day in marked["date"]]


def test_calendar() -> None:
    calendar = build_calendar(date(2026, 3, 18), date(2026, 12, 31))
    rows = {row["date"]: row for row in calendar.iter_rows(named=True)}
    eve, bayram = rows[date(2026, 3, 19)], rows[date(2026, 3, 20)]
    assert (eve["is_half_day"], eve["is_holiday"], eve["days_to_holiday"]) == (True, False, 1)
    assert (bayram["is_holiday"], bayram["days_to_holiday"]) == (True, 0)
    assert (bayram["weekday"], bayram["month"], bayram["week"]) == (5, 3, 12)
    assert [rows[date(2026, 3, day)]["is_weekend"] for day in (20, 21, 22, 23)] == [
        False,
        True,
        True,
        False,
    ]
    assert rows[date(2026, 12, 31)]["days_to_holiday"] == 1  # yılbaşı ertesi yılda


def test_series_is_continuous_and_sums_same_day() -> None:
    rows: list[Sale] = [("a", 0, 2), ("a", 3, 1), ("a", 3, 4), ("b", 2, 7), ("b", 9, 1)]
    series = build_daily_series(sales_frame(rows), START + timedelta(days=4))
    by_product = {
        str(key[0]): group["quantity"].to_list()
        for key, group in series.group_by("product_id", maintain_order=True)
    }
    assert by_product == {"a": [2, 0, 0, 5, 0], "b": [7, 0, 0]}


def test_series_ends_at_last_sale_and_excludes_today() -> None:
    assert series_end(date(2025, 12, 1), TODAY) == date(2025, 12, 1)
    assert series_end(TODAY, TODAY) == date(2025, 12, 31)


def test_features_match_hand_calculation() -> None:
    rows = [("a", day, float(day + 1)) for day in range(31)] + [("b", 30, 500.0)]
    table = run(rows).features
    last = table.filter(product_id="a").row(-1, named=True)
    assert last["quantity"] == 31
    assert [last[f"lag_{lag}"] for lag in (1, 7, 14, 30)] == [30, 24, 17, 1]
    assert [last[f"mean_{window}"] for window in (7, 14, 30)] == [27, 23.5, 15.5]
    assert (last["weekday"], last["month"], last["is_holiday"]) == (3, 2, False)
    early = table.filter(product_id="a").row(6, named=True)
    assert (early["lag_1"], early["lag_7"], early["mean_7"]) == (6, None, None)
    only = table.filter(product_id="b").row(0, named=True)
    assert (only["lag_1"], only["mean_7"]) == (None, None)  # "a" karışmadı


def test_one_off_sale_is_marked_and_capped() -> None:
    rows = [("a", day, 10.0 + day % 3) for day in range(40) if day != 25] + [("a", 25, 300.0)]
    table = run(rows).features
    assert outlier_days(rows) == [25]
    day = table.row(25, named=True)
    assert day["quantity"] == 300 and 12 < day["quantity_clean"] < 30
    assert table.row(26, named=True)["lag_1"] == day["quantity_clean"]


def test_ordinary_patterns_are_not_outliers() -> None:
    sparse = [("a", day * 9, 1.0 + day % 2) for day in range(20)]
    constant = [("a", day, 10.0) for day in range(30)] + [("a", 30, 12.0)]
    few = [("a", day, 1.0) for day in range(9)] + [("a", 9, 100.0)]
    before_holiday = [("a", day, 10.0) for day in range(80)] + [("a", 80, 100.0)]  # 27 Mart
    for rows in (sparse, constant, few, before_holiday):
        assert outlier_days(rows) == []
    assert outlier_days([("a", day, 10.0) for day in range(79)] + [("a", 79, 100.0)]) == [79]


def test_future_sales_do_not_change_the_past() -> None:
    rows = [("a", day, 5.0 + day * 7 % 11) for day in range(100)]
    changed = [*rows[:60], *((product, day, 900.0) for product, day, _ in rows[60:])]
    before, after = run(rows).features, run(changed).features
    assert before.head(60).equals(after.head(60))
    # 60. günün özellikleri o günün kendi satışından da etkilenmez
    columns = [name for name in before.columns if name.startswith(("lag_", "mean_"))]
    assert before.select(columns).row(60) == after.select(columns).row(60)


def test_cold_start_uses_similar_products() -> None:
    products: list[tuple[str, str | None, str]] = [
        ("old1", "çay", "adet"),
        ("old2", "çay", "adet"),
        ("old3", "un", "kg"),
        ("old4", None, "adet"),
        ("new", "çay", "adet"),
        ("unsold", "çay", "adet"),
        ("other-unit", "çay", "kg"),
        ("no-category", None, "adet"),
        ("alone", "çay", "litre"),
    ]
    rates = {"old1": 2.0, "old2": 4.0, "old3": 50.0, "old4": 9.0}
    rows = [(name, day, rate) for name, rate in rates.items() for day in range(120)]
    rows += [("new", day, 1000.0) for day in range(91, 120)]  # 29 gün
    result = {row[0]: (row[1], row[-1]) for row in run(rows, products).cold_start.iter_rows()}
    assert result == {
        "new": (3.0, "category"),
        "unsold": (3.0, "category"),
        "other-unit": (50.0, "tenant"),
        "no-category": (5.0, "tenant"),
        "alone": (None, "none"),
    }
    rows.append(("new", 90, 1.0))  # 30. gün
    assert "new" not in run(rows, products).cold_start["product_id"]


def test_cold_start_ignores_sales_older_than_window() -> None:
    products: list[tuple[str, str | None, str]] = [("a", "k", "adet"), ("n", "k", "adet")]
    rows = [("a", day, 100.0 if day < 30 else 1.0) for day in range(120)]
    assert run(rows, products).cold_start.row(0) == ("n", 1.0, 1.0, 1.0, "category")


def test_nothing_to_prepare() -> None:
    empty = pl.DataFrame(schema=SALES_SCHEMA)
    products = pl.DataFrame(schema=PRODUCT_SCHEMA)
    assert prepare(SalesData(empty, products, None), TODAY) is None
    only_today = pl.DataFrame([("a", TODAY, 1.0)], schema=SALES_SCHEMA, orient="row")
    assert prepare(SalesData(only_today, products, TODAY), TODAY) is None


def test_input_order_does_not_matter() -> None:
    sales = sales_frame([(p, day, day % 5 + 1.0) for p in "ab" for day in range(40)])
    end = START + timedelta(days=39)
    calendar = build_calendar(START, end)
    shuffled = sales.sample(fraction=1, shuffle=True, seed=1)
    expected = mark_outliers(build_daily_series(sales, end), calendar)
    assert mark_outliers(build_daily_series(shuffled, end), calendar).equals(expected)


@pytest.mark.anyio
async def test_dataset_is_tenant_scoped(client: AsyncClient) -> None:
    admin, other = await register(client), await register(client)
    kept = await create_product(client, admin, sku="A", category="Kat")
    deleted = await create_product(client, admin, sku="B")
    for user in (admin, other):
        if user is other:
            await create_product(client, other, sku="A")
        content = "sku;satis_tarihi;miktar\nA;2025-01-01;1,5\nA;2025-01-01;2\nB;2025-01-09;1\n"
        await upload(client, user, "sales", content)
    await client.delete(f"/products/{deleted}", headers=admin.headers)
    tenant = (await client.get("/auth/me", headers=admin.headers)).json()["tenant_id"]
    data = await load_sales_data(UUID(tenant))
    assert data.sales.rows() == [(kept, date(2025, 1, 1), 3.5)]
    assert data.products.rows() == [(kept, "Kat", "adet")]
    assert data.last_sale == date(2025, 1, 9)
    prepared = prepare(data, TODAY)
    assert prepared is not None and prepared.features["quantity"].to_list() == [3.5] + [0.0] * 8
