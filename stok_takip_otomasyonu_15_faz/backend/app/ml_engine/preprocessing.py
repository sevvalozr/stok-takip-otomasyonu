from datetime import date

import polars as pl

OUTLIER_WINDOW = 365
MIN_SALE_DAYS = 10
IQR_FACTOR = 3.0
# Satışı hep aynı olan üründe IQR sıfırdır; küçük bir artış aykırı sayılmasın.
MIN_IQR_RATIO = 0.25
HOLIDAY_RUSH_DAYS = 3


def build_daily_series(sales: pl.DataFrame, end: date) -> pl.DataFrame:
    """Ürün başına ilk satıştan `end` gününe kadar her güne bir satır; satışsız gün 0 olur.

    Girdi ve çıktı sütunları: product_id, date, quantity.
    """
    daily = (
        sales.filter(pl.col("date") <= end)
        .group_by("product_id", "date")
        .agg(pl.col("quantity").sum())
    )
    days = (
        daily.group_by("product_id")
        .agg(pl.col("date").min().alias("start"))
        .select("product_id", pl.date_ranges("start", pl.lit(end)).alias("date"))
        .explode("date")
    )
    return (
        days.join(daily, on=["product_id", "date"], how="left")
        .with_columns(pl.col("quantity").fill_null(0.0))
        .sort("product_id", "date")
    )


def mark_outliers(series: pl.DataFrame, calendar: pl.DataFrame) -> pl.DataFrame:
    """`is_outlier` ve eşikle sınırlanmış `quantity_clean` ekler; `quantity` değişmez.

    Eşik yalnızca önceki satış günlerinden hesaplanır. Satışsız günler dahil edilseydi,
    seyrek satılan ürünün her satışı aykırı görünürdü.
    """
    quantity = pl.col("quantity")

    def previous_quantile(quantile: float) -> pl.Expr:
        return (
            quantity.rolling_quantile(
                quantile, "linear", window_size=OUTLIER_WINDOW, min_samples=MIN_SALE_DAYS
            )
            .shift(1)
            .over("product_id")
        )

    q1, q3 = pl.col("q1"), pl.col("q3")
    iqr = pl.max_horizontal(q3 - q1, q3 * MIN_IQR_RATIO)
    limits = (
        series.filter(quantity > 0)
        .with_columns(previous_quantile(0.25).alias("q1"), previous_quantile(0.75).alias("q3"))
        .select("product_id", "date", (q3 + IQR_FACTOR * iqr).alias("limit"))
    )
    # Tatil öncesi artış her yıl tekrarlanır; tatil ve öncesi aykırı sayılmaz.
    rush = calendar.select("date", (pl.col("days_to_holiday") <= HOLIDAY_RUSH_DAYS).alias("rush"))
    is_outlier = (quantity > pl.col("limit")).fill_null(False) & ~pl.col("rush")
    return (
        series.join(limits, on=["product_id", "date"], how="left")
        .join(rush, on="date", how="left")
        .with_columns(is_outlier.alias("is_outlier"))
        .with_columns(
            pl.when("is_outlier").then("limit").otherwise("quantity").alias("quantity_clean")
        )
        .drop("limit", "rush")
        .sort("product_id", "date")
    )
