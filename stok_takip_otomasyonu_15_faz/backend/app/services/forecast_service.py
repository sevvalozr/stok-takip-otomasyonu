from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from anyio import to_thread
from sqlalchemy import delete, insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import today
from app.core.pagination import CursorQuery, fetch_page
from app.database import tenant_session
from app.ml_engine.dataset import load_sales_data
from app.ml_engine.forecasting import ForecastResult, run_forecast
from app.ml_engine.panel import HORIZON
from app.models import Forecast, ForecastModel, ForecastTotal, Product
from app.services.errors import ConflictError, NotFoundError

KEPT_VERSIONS = 3
_CHUNK = 5000
# Okuma ve hesap bittiğindeki yüzdeler; 1.000 üründe hesap sürenin yaklaşık %87'siydi
_LOADED, _CALCULATED = 5, 90
_LOCK = text("SELECT pg_try_advisory_xact_lock(hashtextextended('forecast:' || :tenant_id, 0))")


def _bounds(lower: float, expected: float, upper: float) -> tuple[float, float, float]:
    # Yuvarlama sıralamayı bozamaz: üç değer de aynı basamağa yuvarlanır.
    return round(lower, 3), round(expected, 3), round(upper, 3)


def _daily_rows(result: ForecastResult, tenant_id: UUID, version: str) -> Iterator[dict[str, Any]]:
    days = [result.start + timedelta(days=offset) for offset in range(HORIZON)]
    for product in result.products:
        daily = product.daily
        for day, *values in zip(days, daily.lower, daily.expected, daily.upper, strict=True):
            lower, expected, upper = _bounds(*(float(value) for value in values))
            yield {
                "tenant_id": tenant_id,
                "product_id": UUID(product.product_id),
                "forecast_date": day,
                "lower_bound": lower,
                "expected_demand": expected,
                "upper_bound": upper,
                "model_version": version,
            }


def _total_row(result: ForecastResult, index: int, tenant_id: UUID, version: str) -> dict[str, Any]:
    product = result.products[index]
    row: dict[str, Any] = {
        "tenant_id": tenant_id,
        "product_id": UUID(product.product_id),
        "start_date": result.start,
        "method": product.method,
        "low_confidence": product.low_confidence,
        "rmse": product.rmse,
        "wape": product.wape,
        "mape": product.mape,
        "accuracy_30": product.accuracy_30,
        "model_version": version,
    }
    for days, values in product.totals.items():
        names = (f"lower_{days}", f"expected_{days}", f"upper_{days}")
        row |= dict(zip(names, _bounds(*values), strict=True))
    return row


async def _save(
    session: AsyncSession, tenant_id: UUID, version: str, result: ForecastResult
) -> None:
    # Hesap sürerken silinen ürünlere tahmin yazılmaz.
    active = set(await session.scalars(select(Product.id).where(Product.deleted_at.is_(None))))
    result = ForecastResult(
        start=result.start,
        products=[item for item in result.products if UUID(item.product_id) in active],
        artifact=result.artifact,
    )
    await session.execute(delete(Forecast))
    await session.execute(delete(ForecastTotal))
    rows = list(_daily_rows(result, tenant_id, version))
    for start in range(0, len(rows), _CHUNK):
        await session.execute(insert(Forecast), rows[start : start + _CHUNK])
    totals = [
        _total_row(result, index, tenant_id, version) for index in range(len(result.products))
    ]
    if totals:
        await session.execute(insert(ForecastTotal), totals)
    methods = [product.method for product in result.products]
    session.add(
        ForecastModel(
            tenant_id=tenant_id,
            version=version,
            start_date=result.start,
            summary={
                "product_count": len(methods),
                "methods": {name: methods.count(name) for name in sorted(set(methods))},
            },
            artifact=result.artifact,
        )
    )
    await session.flush()
    newest = select(ForecastModel.id).order_by(ForecastModel.id.desc()).limit(KEPT_VERSIONS)
    await session.execute(delete(ForecastModel).where(ForecastModel.id.not_in(newest)))


async def generate_forecasts(
    tenant_id: UUID,
    workers: int | None = None,
    on_progress: Callable[[str, int], None] = lambda _step, _percent: None,
) -> str | None:
    """Tüm ürünleri tahmin edip öncekinin yerine yazar; satış yoksa None döner.

    Dakikalar sürebilir: hesap sırasında veritabanı işlemi açık tutulmaz.
    """

    def calculated(fraction: float) -> None:
        on_progress("forecasting", _LOADED + round((_CALCULATED - _LOADED) * fraction))

    on_progress("loading", 0)
    data = await load_sales_data(tenant_id)
    calculated(0)
    result = await to_thread.run_sync(run_forecast, data, today(), workers, calculated)
    if result is None:
        return None
    on_progress("saving", _CALCULATED)
    version = f"{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}"
    async with tenant_session(tenant_id) as session:
        if not await session.scalar(_LOCK, {"tenant_id": str(tenant_id)}):
            raise ConflictError("Firmanız için başka bir tahmin kaydediliyor.")
        await _save(session, tenant_id, version, result)
    return version


async def list_totals(
    tenant_id: UUID, query: CursorQuery
) -> tuple[Sequence[ForecastTotal], str | None]:
    statement = (
        select(ForecastTotal)
        .join(Product, Product.id == ForecastTotal.product_id)
        .where(Product.deleted_at.is_(None))
    )
    async with tenant_session(tenant_id) as session:
        return await fetch_page(
            session, statement, query, [ForecastTotal.product_id], descending=False
        )


async def get_product_forecast(
    tenant_id: UUID, product_id: UUID
) -> tuple[ForecastTotal, Sequence[Forecast]]:
    async with tenant_session(tenant_id) as session:
        total = await session.scalar(
            select(ForecastTotal)
            .join(Product, Product.id == ForecastTotal.product_id)
            .where(ForecastTotal.product_id == product_id, Product.deleted_at.is_(None))
        )
        if total is None:
            raise NotFoundError("Bu ürün için tahmin bulunamadı.")
        daily = await session.scalars(
            select(Forecast)
            .where(Forecast.product_id == product_id, Forecast.model_version == total.model_version)
            .order_by(Forecast.forecast_date)
        )
        return total, daily.all()
