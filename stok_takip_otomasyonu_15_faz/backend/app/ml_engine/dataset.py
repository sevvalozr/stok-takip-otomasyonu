from dataclasses import dataclass
from datetime import date
from uuid import UUID

import polars as pl
from sqlalchemy import Double, cast, func, select

from app.database import tenant_session
from app.models import Product, SalesHistory

SALES_SCHEMA = pl.Schema({"product_id": pl.String, "date": pl.Date, "quantity": pl.Float64})
PRODUCT_SCHEMA = pl.Schema({"product_id": pl.String, "category": pl.String, "unit": pl.String})


@dataclass(frozen=True)
class SalesData:
    sales: pl.DataFrame
    products: pl.DataFrame
    last_sale: date | None


async def load_sales_data(tenant_id: UUID) -> SalesData:
    """Silinmemiş ürünleri ve günlük satış toplamlarını okur."""
    products = select(Product.id, Product.category, Product.unit).where(
        Product.deleted_at.is_(None)
    )
    sales = (
        select(
            SalesHistory.product_id,
            SalesHistory.sale_date,
            cast(func.sum(SalesHistory.quantity), Double),
        )
        .join(Product, Product.id == SalesHistory.product_id)
        .where(Product.deleted_at.is_(None))
        .group_by(SalesHistory.product_id, SalesHistory.sale_date)
    )
    async with tenant_session(tenant_id) as session:
        product_rows = (await session.execute(products)).all()
        sales_rows = (await session.execute(sales)).all()
        # Silinen ürünün satışı da firmanın o gün satış girdiğini gösterir.
        last_sale = await session.scalar(select(func.max(SalesHistory.sale_date)))
    return SalesData(
        sales=pl.DataFrame(
            [(str(product), day, quantity) for product, day, quantity in sales_rows],
            schema=SALES_SCHEMA,
            orient="row",
        ),
        products=pl.DataFrame(
            [(str(product), category, unit) for product, category, unit in product_rows],
            schema=PRODUCT_SCHEMA,
            orient="row",
        ),
        last_sale=last_sale,
    )
