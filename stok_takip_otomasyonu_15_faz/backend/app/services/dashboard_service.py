from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, func, select

from app.core.cache import cached
from app.core.clock import today
from app.database import tenant_session
from app.models import Product, SalesHistory
from app.schemas.dashboard import (
    CategoryList,
    CategorySummary,
    DashboardSummary,
    Period,
    SalesTotals,
    TopProduct,
    TopProductList,
)

TOP_PRODUCT_COUNT = 10
MAX_CATEGORIES = 100
_ACTIVE = Product.deleted_at.is_(None)
_LOW_STOCK = Product.current_stock < Product.min_stock_threshold
_QUANTITY = func.coalesce(func.sum(SalesHistory.quantity), 0)
_REVENUE = func.coalesce(
    func.round(func.sum(SalesHistory.quantity * SalesHistory.unit_price), 2), 0
)


def _between(start: date, end: date) -> ColumnElement[bool]:
    return SalesHistory.sale_date.between(start, end)


async def get_summary(tenant_id: UUID, period: Period) -> DashboardSummary:
    end = today()
    start = end - timedelta(days=period - 1)
    previous_start = start - timedelta(days=period)

    async def load() -> DashboardSummary:
        async with tenant_session(tenant_id) as session:
            products, low, out = (
                await session.execute(
                    select(
                        func.count(),
                        func.count().filter(_LOW_STOCK),
                        func.count().filter(Product.current_stock == 0),
                    ).where(_ACTIVE)
                )
            ).one()
            totals = []
            for period_filter in (
                _between(start, end),
                _between(previous_start, start - timedelta(days=1)),
            ):
                quantity, revenue, unpriced = (
                    await session.execute(
                        select(
                            _QUANTITY,
                            _REVENUE,
                            func.count().filter(SalesHistory.unit_price.is_(None)),
                        ).where(period_filter)
                    )
                ).one()
                totals.append(
                    SalesTotals(quantity=quantity, revenue=revenue, unpriced_sales_count=unpriced)
                )
            last_sale_date = await session.scalar(select(func.max(SalesHistory.sale_date)))
        return DashboardSummary(
            date_from=start,
            date_to=end,
            product_count=products,
            low_stock_count=low,
            out_of_stock_count=out,
            current=totals[0],
            previous=totals[1],
            last_sale_date=last_sale_date,
        )

    return await cached(tenant_id, "summary", f"{period}:{end}", DashboardSummary, load)


async def get_categories(tenant_id: UUID) -> CategoryList:
    async def load() -> CategoryList:
        count = func.count()
        statement = (
            select(Product.category, count, count.filter(_LOW_STOCK))
            .where(_ACTIVE)
            .group_by(Product.category)
            .order_by(count.desc(), Product.category)
            .limit(MAX_CATEGORIES)
        )
        async with tenant_session(tenant_id) as session:
            rows = (await session.execute(statement)).all()
        return CategoryList(
            items=[
                CategorySummary(category=category, product_count=total, low_stock_count=low)
                for category, total, low in rows
            ]
        )

    return await cached(tenant_id, "categories", "all", CategoryList, load)


async def get_top_products(tenant_id: UUID, period: Period) -> TopProductList:
    end = today()
    start = end - timedelta(days=period - 1)

    async def load() -> TopProductList:
        top = (
            select(
                SalesHistory.product_id,
                _QUANTITY.label("quantity"),
                _REVENUE.label("revenue"),
            )
            .where(_between(start, end))
            .group_by(SalesHistory.product_id)
            .order_by(_QUANTITY.desc(), SalesHistory.product_id)
            .limit(TOP_PRODUCT_COUNT)
            .subquery()
        )
        # Sonradan silinen ürünler de satıldıkları dönemde listelenir.
        statement = (
            select(Product, top.c.quantity, top.c.revenue)
            .join(top, top.c.product_id == Product.id)
            .order_by(top.c.quantity.desc(), Product.id)
        )
        async with tenant_session(tenant_id) as session:
            rows = (await session.execute(statement)).all()
        return TopProductList(
            date_from=start,
            date_to=end,
            items=[
                TopProduct(
                    product_id=product.id,
                    sku=product.sku,
                    name=product.name,
                    unit=product.unit,
                    quantity=quantity,
                    revenue=revenue,
                )
                for product, quantity, revenue in rows
            ],
        )

    return await cached(tenant_id, "top-products", f"{period}:{end}", TopProductList, load)
