from typing import Literal

import polars as pl

LAGS = (1, 7, 14, 30)
WINDOWS = (7, 14, 30)


def add_features(
    series: pl.DataFrame,
    calendar: pl.DataFrame,
    source: Literal["quantity", "quantity_clean"] = "quantity_clean",
) -> pl.DataFrame:
    """Takvim, gecikme ve hareketli ortalama sütunlarını ekler.

    Günün kendi satışı özelliklerine girmez; yeterli geçmiş yoksa değer boş kalır.
    `series` ürün ve tarihe göre sıralı ve kesintisiz olmalıdır.
    """
    value = pl.col(source)
    lags = [value.shift(lag).over("product_id").alias(f"lag_{lag}") for lag in LAGS]
    means = [
        value.shift(1).rolling_mean(window).over("product_id").alias(f"mean_{window}")
        for window in WINDOWS
    ]
    return series.with_columns(*lags, *means).join(
        calendar, on="date", how="left", maintain_order="left"
    )
