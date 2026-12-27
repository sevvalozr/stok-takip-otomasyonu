from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import numpy as np
from anyio import to_thread
from sqlalchemy import Double, Row, Select, cast, func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert

from app.core.clock import today
from app.core.pagination import CursorQuery, decode_cursor, encode_cursor
from app.database import tenant_session
from app.models import Forecast, ForecastTotal, Product, ReorderSettings
from app.schemas.recommendations import (
    PlannedOrder,
    QuantityMethod,
    RecommendationResponse,
    ReorderInputsResponse,
    ReorderSettingsBody,
)
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.errors import NotFoundError
from app.services.reorder import Costs, Item, plan_order, safety_stock, stockout_in_days

_STALE_FORECAST_DAYS = 14
_WHOLE_UNITS = {"adet"}


async def get_settings(tenant_id: UUID) -> ReorderSettingsBody:
    async with tenant_session(tenant_id) as session:
        settings = await session.scalar(select(ReorderSettings))
    return ReorderSettingsBody.model_validate(settings) if settings else ReorderSettingsBody()


async def update_settings(actor: Actor, body: ReorderSettingsBody) -> ReorderSettingsBody:
    values = body.model_dump()
    async with tenant_session(actor.tenant_id) as session:
        stored = await session.scalar(select(ReorderSettings).with_for_update())
        old = (
            ReorderSettingsBody.model_validate(stored) if stored else ReorderSettingsBody()
        ).model_dump()
        await session.execute(
            insert(ReorderSettings)
            .values(tenant_id=actor.tenant_id, **values)
            .on_conflict_do_update(
                index_elements=["tenant_id"], set_=values | {"updated_at": func.now()}
            )
        )
        changed = {name for name in values if values[name] != old[name]}
        if changed:
            audit_service.record(
                session,
                actor,
                AuditAction.REORDER_SETTINGS_UPDATE,
                actor.tenant_id,
                old={name: old[name] for name in changed},
                new={name: values[name] for name in changed},
            )
    return body


def _amount(value: float) -> Decimal:
    return round(Decimal(value), 3)


def _item(row: Row[Any], settings: ReorderSettingsBody, day: date) -> Item:
    return Item(
        stock=float(row.current_stock),
        daily_demand=np.asarray(row.daily, dtype=np.float64),
        elapsed_days=max(0, (day - row.start_date).days),
        lead_time_days=(
            settings.lead_time_days if row.lead_time_days is None else row.lead_time_days
        ),
        safety_stock=float(row.safety_stock),
        rmse=row.rmse,
        unit_cost=None if row.unit_cost is None else float(row.unit_cost),
        whole_units=row.unit.casefold() in _WHOLE_UNITS,
    )


def _costs(settings: ReorderSettingsBody) -> Costs:
    order_cost = None if settings.order_cost is None else float(settings.order_cost)
    return Costs(order_cost, float(settings.holding_rate))


def _stockout_date(day: date, in_days: int | None) -> date | None:
    # Çok yavaş satılan üründe tarih takvimin sonunu aşabilir.
    return None if in_days is None or in_days > 3650 else day + timedelta(days=in_days)


def _recommend(
    row: Row[Any], settings: ReorderSettingsBody, costs: Costs, day: date
) -> RecommendationResponse | None:
    item = _item(row, settings, day)
    order = plan_order(item, costs)
    if order is None:
        return None
    return RecommendationResponse(
        product_id=row.id,
        sku=row.sku,
        name=row.name,
        unit=row.unit,
        order_date=day + timedelta(days=order.in_days),
        quantity=_amount(order.quantity),
        quantity_method=QuantityMethod.EOQ if order.uses_eoq else QuantityMethod.THIRTY_DAYS,
        current_stock=row.current_stock,
        stock_at_order=_amount(order.stock_at_order),
        stockout_date=_stockout_date(day, order.stockout_in_days),
        lead_time_days=item.lead_time_days,
        lead_time_is_default=row.lead_time_days is None,
        lead_time_demand=_amount(order.lead_time_demand),
        safety_stock=_amount(order.safety_stock),
        safety_stock_is_calculated=row.safety_stock <= 0,
        reorder_point=_amount(order.reorder_point),
        forecast_start_date=row.start_date,
        forecast_is_stale=item.elapsed_days > _STALE_FORECAST_DAYS,
        low_confidence=row.low_confidence,
    )


def _urgency(item: RecommendationResponse) -> tuple[date, date, UUID]:
    return item.order_date, item.stockout_date or date.max, item.product_id


def _recommend_all(
    rows: Sequence[Row[Any]], settings: ReorderSettingsBody, day: date
) -> list[RecommendationResponse]:
    costs = _costs(settings)
    items = (_recommend(row, settings, costs, day) for row in rows)
    return sorted((item for item in items if item is not None), key=_urgency)


def _products_with_forecast() -> Select[*tuple[Any, ...]]:
    ordered = aggregate_order_by(cast(Forecast.expected_demand, Double), Forecast.forecast_date)
    daily = (
        select(Forecast.product_id, func.array_agg(ordered).label("daily"))
        .group_by(Forecast.product_id)
        .subquery()
    )
    return (
        select(
            Product.id,
            Product.sku,
            Product.name,
            Product.unit,
            Product.current_stock,
            Product.safety_stock,
            Product.lead_time_days,
            Product.unit_cost,
            ForecastTotal.start_date,
            ForecastTotal.rmse,
            ForecastTotal.low_confidence,
            daily.c.daily,
        )
        .join(ForecastTotal, ForecastTotal.product_id == Product.id)
        .join(daily, daily.c.product_id == Product.id)
        .where(Product.deleted_at.is_(None))
    )


async def list_recommendations(
    tenant_id: UUID, query: CursorQuery
) -> tuple[list[RecommendationResponse], str | None]:
    """Öneriler saklanmaz: stok değişince bir sonraki istek yeni durumu gösterir."""
    after = decode_cursor(query.cursor, [date, date, UUID]) if query.cursor else None
    statement = _products_with_forecast()
    settings = await get_settings(tenant_id)
    async with tenant_session(tenant_id) as session:
        rows = (await session.execute(statement)).all()
    items = await to_thread.run_sync(_recommend_all, rows, settings, today())
    if after is not None:
        items = [item for item in items if _urgency(item) > after]
    page = items[: query.limit]
    return page, encode_cursor(_urgency(page[-1])) if len(items) > query.limit else None


async def get_product_reorder(tenant_id: UUID, product_id: UUID) -> ReorderInputsResponse:
    settings = await get_settings(tenant_id)
    async with tenant_session(tenant_id) as session:
        statement = _products_with_forecast().where(Product.id == product_id)
        row = (await session.execute(statement)).one_or_none()
    if row is None:
        raise NotFoundError("Bu ürün için tahmin bulunamadı.")
    day = today()
    item = _item(row, settings, day)
    order = plan_order(item, _costs(settings))
    return ReorderInputsResponse(
        today=day,
        forecast_start_date=row.start_date,
        forecast_is_stale=item.elapsed_days > _STALE_FORECAST_DAYS,
        current_stock=row.current_stock,
        lead_time_days=item.lead_time_days,
        lead_time_is_default=row.lead_time_days is None,
        safety_stock=safety_stock(item),
        safety_stock_is_calculated=row.safety_stock <= 0,
        stockout_date=_stockout_date(day, stockout_in_days(item)),
        order=order
        and PlannedOrder(
            order_date=day + timedelta(days=order.in_days), quantity=_amount(order.quantity)
        ),
    )
