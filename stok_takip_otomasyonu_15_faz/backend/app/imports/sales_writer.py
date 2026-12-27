"""Geçici tablodaki satış satırlarını satış geçmişine ekler; stok değişmez."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.imports.report import MAX_REPORTED, ImportReport, Issue
from app.services.audit_service import Actor

STAGING_COLUMNS = ("line", "sku", "sale_date", "quantity", "unit_price")
CREATE_STAGING = """
CREATE TEMP TABLE import_sales (
  line integer, sku text, sale_date date, quantity numeric(14,3), unit_price numeric(14,2),
  product_id uuid
) ON COMMIT DROP
"""
_MATCH_PRODUCTS = """
UPDATE import_sales s SET product_id = p.id
FROM products p WHERE p.sku = s.sku AND p.deleted_at IS NULL
"""
_INSERT_SALES = """
INSERT INTO sales_history (tenant_id, product_id, sale_date, quantity, unit_price)
SELECT :tenant_id, product_id, sale_date, quantity, unit_price
FROM import_sales WHERE product_id IS NOT NULL
"""
_COUNTS = "SELECT count(product_id), count(*) - count(product_id) FROM import_sales"
_ERRORS = """
SELECT line FROM import_sales WHERE product_id IS NULL ORDER BY line LIMIT :limit
"""


async def apply_sales(session: AsyncSession, actor: Actor, report: ImportReport) -> None:
    await session.execute(text("ANALYZE import_sales"))
    await session.execute(text(_MATCH_PRODUCTS))
    await session.execute(text(_INSERT_SALES), {"tenant_id": actor.tenant_id})
    created, rejected = (await session.execute(text(_COUNTS))).one()
    report.created_count = created
    report.error_count += rejected
    for line in await session.scalars(text(_ERRORS), {"limit": MAX_REPORTED}):
        report.errors.append(Issue(line, "sku", "SKU kayıtlı değil"))
