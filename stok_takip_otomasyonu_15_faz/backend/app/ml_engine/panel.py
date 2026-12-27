"""Ürün serilerini tek tabloda tutar: satır ürün, sütun gün. Tüm seriler aynı gün biter."""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import numpy.typing as npt
import polars as pl

from app.ml_engine.calendar import build_calendar
from app.ml_engine.features import LAGS, WINDOWS, add_features

HORIZON = 90
Array = npt.NDArray[np.float64]
HISTORY_COLUMNS = [f"lag_{lag}" for lag in LAGS] + [f"mean_{window}" for window in WINDOWS]
CALENDAR_COLUMNS = [
    "weekday",
    "month",
    "week",
    "is_weekend",
    "is_holiday",
    "is_half_day",
    "days_to_holiday",
]


@dataclass(frozen=True)
class Panel:
    product_ids: list[str]
    start: date
    actual: Array  # [ürün, gün]; ürünün ilk satışından öncesi NaN
    clean: Array  # aykırı değerleri sınırlanmış miktar
    history: npt.NDArray[np.float32]  # [ürün, gün + 1, özellik]; günün başında bilinenler
    calendar: npt.NDArray[np.float32]  # [gün + HORIZON, özellik]

    @property
    def days(self) -> int:
        return int(self.actual.shape[1])

    @property
    def first_day(self) -> npt.NDArray[np.int64]:
        """Her ürünün ilk satış gününün sırası."""
        return np.argmax(~np.isnan(self.actual), axis=1)

    def until(self, day: int) -> "Panel":
        """Yalnızca `day` gününden önce bilinenleri içeren kopya."""
        keep = self.first_day < day
        return Panel(
            product_ids=[name for name, kept in zip(self.product_ids, keep, strict=True) if kept],
            start=self.start,
            actual=self.actual[keep, :day],
            clean=self.clean[keep, :day],
            history=self.history[keep, : day + 1],
            calendar=self.calendar[: day + HORIZON],
        )


def build_panel(series: pl.DataFrame, end: date) -> Panel:
    """`series`: product_id, date, quantity, quantity_clean (kesintisiz günlük)."""
    start = series["date"].min()
    assert isinstance(start, date)
    calendar = build_calendar(start, end + timedelta(days=HORIZON))
    columns = ["product_id", "date", "quantity", "quantity_clean"]
    series = series.select(columns)
    # Son günün ertesi satırı, tahminin yapıldığı anda bilinen özellikleri taşır.
    tomorrow = (
        series.select("product_id")
        .unique()
        .with_columns(
            pl.lit(end + timedelta(days=1)).alias("date"),
            pl.lit(None, pl.Float64).alias("quantity"),
            pl.lit(None, pl.Float64).alias("quantity_clean"),
        )
    )
    table = add_features(pl.concat([series, tomorrow]).sort("product_id", "date"), calendar)
    products = table["product_id"].unique(maintain_order=True)
    row = table["product_id"].rle_id().to_numpy()
    day = (table["date"] - start).dt.total_days().to_numpy()
    shape = (len(products), (end - start).days + 2)

    def scatter(column: str) -> Array:
        values = np.full(shape, np.nan)
        values[row, day] = table[column].to_numpy()
        return values

    return Panel(
        product_ids=products.to_list(),
        start=start,
        actual=scatter("quantity")[:, :-1],
        clean=scatter("quantity_clean")[:, :-1],
        history=np.stack([scatter(name) for name in HISTORY_COLUMNS], axis=2).astype(np.float32),
        calendar=calendar.select(CALENDAR_COLUMNS).cast(pl.Float32).to_numpy(),
    )
