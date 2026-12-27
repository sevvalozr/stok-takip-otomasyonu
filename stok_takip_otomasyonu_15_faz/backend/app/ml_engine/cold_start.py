from datetime import date, timedelta

import polars as pl

MIN_HISTORY_DAYS = 30
RATE_WINDOW_DAYS = 90


def _spread(name: str) -> list[pl.Expr]:
    """Benzer ürünlerin satış hızı: ortalama ve %95'inin aralığı (ortalamayı hep kapsar)."""
    rate, mean = pl.col("rate"), pl.col("rate").mean()
    return [
        mean.alias(name),
        pl.min_horizontal(rate.quantile(0.025, "linear"), mean).alias(f"{name}_low"),
        pl.max_horizontal(rate.quantile(0.975, "linear"), mean).alias(f"{name}_high"),
    ]


def estimate_cold_start(series: pl.DataFrame, products: pl.DataFrame, end: date) -> pl.DataFrame:
    """Geçmişi yetersiz ürünler için benzer ürünlerin ortalama günlük satışını verir.

    `products`: product_id, category, unit. Çıktı: product_id, daily_rate, rate_low ve
    rate_high (benzer ürünlerin %95'inin aralığı), source (category, tenant veya none).
    Birimi farklı ürünler birbirine örnek olamaz.
    """
    history = series.group_by("product_id").agg(pl.len().alias("days"))
    known = products.join(history, on="product_id", how="left").with_columns(
        (pl.col("days").fill_null(0) >= MIN_HISTORY_DAYS).alias("has_history")
    )
    rates = (
        series.filter(pl.col("date") > end - timedelta(days=RATE_WINDOW_DAYS))
        .group_by("product_id")
        .agg(pl.col("quantity_clean").mean().alias("rate"))
    )
    peers = known.filter("has_history").join(rates, on="product_id")
    by_category = peers.group_by("category", "unit").agg(_spread("by_category"))
    by_unit = peers.group_by("unit").agg(_spread("by_unit"))
    # Kategorisi boş ürünler birbirine benzer sayılmaz (null anahtarlar eşleşmez).
    return (
        known.filter(~pl.col("has_history"))
        .join(by_category, on=["category", "unit"], how="left")
        .join(by_unit, on="unit", how="left")
        .select(
            "product_id",
            pl.coalesce("by_category", "by_unit").alias("daily_rate"),
            pl.coalesce("by_category_low", "by_unit_low").alias("rate_low"),
            pl.coalesce("by_category_high", "by_unit_high").alias("rate_high"),
            pl.when(pl.col("by_category").is_not_null())
            .then(pl.lit("category"))
            .when(pl.col("by_unit").is_not_null())
            .then(pl.lit("tenant"))
            .otherwise(pl.lit("none"))
            .alias("source"),
        )
        .sort("product_id")
    )
