from datetime import date, timedelta

import holidays
import polars as pl


def build_calendar(start: date, end: date) -> pl.DataFrame:
    """Her gün için takvim ve Türkiye resmi tatil bilgisi."""
    # Son günün "sonraki tatil" bilgisi ertesi yıla taşabilir.
    years = range(start.year, end.year + 2)
    public = sorted(holidays.country_holidays("TR", years=years))
    half_days = sorted(holidays.country_holidays("TR", years=years, categories=("half_day",)))
    next_holidays = pl.DataFrame({"next_holiday": public}, schema={"next_holiday": pl.Date})
    day = pl.col("date")
    return (
        pl.DataFrame({"date": pl.date_range(start, end, eager=True)})
        .join_asof(next_holidays, left_on="date", right_on="next_holiday", strategy="forward")
        .select(
            day,
            day.dt.weekday().alias("weekday"),  # 1 = pazartesi
            day.dt.month().alias("month"),
            day.dt.week().alias("week"),
            (day.dt.weekday() >= 6).alias("is_weekend"),
            (day == pl.col("next_holiday")).alias("is_holiday"),
            day.is_in(half_days).alias("is_half_day"),
            (pl.col("next_holiday") - day).dt.total_days().alias("days_to_holiday"),
        )
    )


def series_end(last_sale: date, today: date) -> date:
    """Son satış günü; içinde bulunulan gün henüz bitmediği için dahil edilmez."""
    return min(last_sale, today - timedelta(days=1))
