from dataclasses import dataclass
from datetime import date

import polars as pl

from app.ml_engine.calendar import build_calendar, series_end
from app.ml_engine.cold_start import estimate_cold_start
from app.ml_engine.dataset import SalesData
from app.ml_engine.features import add_features
from app.ml_engine.preprocessing import build_daily_series, mark_outliers


@dataclass(frozen=True)
class PreparedData:
    """`features` tüm ürünlerin serisini, `cold_start` geçmişi yetersiz ürünleri içerir."""

    features: pl.DataFrame
    cold_start: pl.DataFrame
    end: date


def prepare(data: SalesData, today: date) -> PreparedData | None:
    """Tüm adımları sırayla çalıştırır; bitmiş bir satış günü yoksa None döner."""
    if data.last_sale is None:
        return None
    end = series_end(data.last_sale, today)
    series = build_daily_series(data.sales, end)
    if series.is_empty():
        return None
    calendar = build_calendar(series["date"].min(), end)  # type: ignore[arg-type]
    series = mark_outliers(series, calendar)
    return PreparedData(
        features=add_features(series, calendar),
        cold_start=estimate_cold_start(series, data.products, end),
        end=end,
    )
