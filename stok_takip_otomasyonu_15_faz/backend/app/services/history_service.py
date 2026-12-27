"""Grafikte gösterilen günlük satış geçmişi."""

from datetime import date
from decimal import Decimal
from uuid import UUID

import polars as pl
from anyio import to_thread
from sqlalchemy import Double, cast, func, select

from app.core.clock import today
from app.database import tenant_session
from app.ml_engine.calendar import build_calendar, series_end
from app.ml_engine.dataset import SALES_SCHEMA
from app.ml_engine.preprocessing import build_daily_series, mark_outliers
from app.models import Product, SalesHistory
from app.schemas.forecasts import SalesDay
from app.services.errors import NotFoundError


def _amount(value: float) -> Decimal:
    return round(Decimal(value), 3)


def _mark(sales: pl.DataFrame, last_day: date, days: int) -> list[SalesDay]:
    # Eşik önceki satışlardan gelir: hesap tüm geçmişle yapılır, sonra kısaltılır.
    series = build_daily_series(sales, last_day)
    if series.is_empty():
        return []
    calendar = build_calendar(series["date"].min(), last_day)  # type: ignore[arg-type]
    rows = mark_outliers(series, calendar).tail(days)
    return [
        SalesDay(
            day=row["date"],
            quantity=_amount(row["quantity"]),
            usual_limit=_amount(row["quantity_clean"]) if row["is_outlier"] else None,
        )
        for row in rows.iter_rows(named=True)
    ]


async def get_sales_history(tenant_id: UUID, product_id: UUID, days: int) -> list[SalesDay]:
    async with tenant_session(tenant_id) as session:
        exists = await session.scalar(
            select(Product.id).where(Product.id == product_id, Product.deleted_at.is_(None))
        )
        if exists is None:
            raise NotFoundError("Ürün bulunamadı.")
        rows = (
            await session.execute(
                select(SalesHistory.sale_date, cast(func.sum(SalesHistory.quantity), Double))
                .where(SalesHistory.product_id == product_id)
                .group_by(SalesHistory.sale_date)
            )
        ).all()
        # Tahminle aynı son gün: firmanın satış girdiği son gün
        last_sale = await session.scalar(select(func.max(SalesHistory.sale_date)))
    if last_sale is None or not rows:
        return []
    sales = pl.DataFrame(
        [(str(product_id), day, quantity) for day, quantity in rows],
        schema=SALES_SCHEMA,
        orient="row",
    )
    return await to_thread.run_sync(_mark, sales, series_end(last_sale, today()), days)
