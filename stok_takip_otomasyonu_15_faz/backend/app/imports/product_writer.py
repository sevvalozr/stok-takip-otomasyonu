"""Geçici tablodaki ürün satırlarını tek transaction'da ürünlere uygular."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.imports.report import MAX_REPORTED, ImportReport, Issue
from app.services.audit_service import Actor, AuditAction

STAGING_COLUMNS = (
    "line",
    "sku",
    "barcode",
    "name",
    "category",
    "unit",
    "min_stock_threshold",
    "safety_stock",
    "lead_time_days",
    "unit_cost",
    "initial_stock",
)
CREATE_STAGING = """
CREATE TEMP TABLE import_products (
  line integer, sku text, barcode text, name text, category text, unit text,
  min_stock_threshold numeric(14,3), safety_stock numeric(14,3),
  lead_time_days numeric(3,0), unit_cost numeric(14,2), initial_stock numeric(14,3),
  product_id uuid, is_new boolean NOT NULL DEFAULT false,
  error_column text, error text
) ON COMMIT DROP
"""

_LOCK_EXISTING = """
SELECT count(*) FROM (
  SELECT p.id FROM products p JOIN import_products s ON s.sku = p.sku
  WHERE p.deleted_at IS NULL ORDER BY p.id FOR NO KEY UPDATE OF p
) locked
"""
_MATCH_EXISTING = """
UPDATE import_products s SET product_id = p.id
FROM products p WHERE p.sku = s.sku AND p.deleted_at IS NULL
"""
_REJECT_MISSING_NAME = """
UPDATE import_products SET error_column = 'ad', error = 'Yeni ürün için ad zorunludur'
WHERE product_id IS NULL AND name IS NULL
"""
_REJECT_USED_BARCODE = """
UPDATE import_products s
SET error_column = 'barkod', error = 'Bu barkod başka bir üründe kullanılıyor'
FROM products p
WHERE p.barcode = s.barcode AND p.deleted_at IS NULL AND s.error IS NULL
  AND p.id IS DISTINCT FROM s.product_id
"""
_ASSIGN_NEW_IDS = """
UPDATE import_products SET product_id = uuidv7(), is_new = true
WHERE product_id IS NULL AND error IS NULL
"""
_INSERT_PRODUCTS = """
INSERT INTO products (id, tenant_id, sku, barcode, name, category, unit,
                      min_stock_threshold, safety_stock, lead_time_days, unit_cost,
                      current_stock)
SELECT product_id, :tenant_id, sku, barcode, name, category, COALESCE(unit, 'adet'),
       COALESCE(min_stock_threshold, 0), COALESCE(safety_stock, 0),
       lead_time_days, unit_cost, COALESCE(initial_stock, 0)
FROM import_products WHERE is_new
"""
_AUDIT_NEW = """
INSERT INTO audit_logs (tenant_id, user_id, ip_address, action, entity_type, entity_id, new_value)
SELECT :tenant_id, :user_id, CAST(:ip AS inet), :action, 'product', p.id,
       jsonb_build_object(
         'sku', p.sku, 'barcode', p.barcode, 'name', p.name, 'category', p.category,
         'unit', p.unit, 'min_stock_threshold', p.min_stock_threshold::text,
         'safety_stock', p.safety_stock::text, 'lead_time_days', p.lead_time_days,
         'unit_cost', p.unit_cost::text)
FROM import_products s JOIN products p ON p.id = s.product_id WHERE s.is_new
"""
_INSERT_MOVEMENTS = """
INSERT INTO stock_movements (tenant_id, product_id, user_id, movement_type, quantity, note)
SELECT :tenant_id, product_id, :user_id, 'GİRİŞ', initial_stock, 'Başlangıç stoğu (toplu aktarım)'
FROM import_products WHERE is_new AND initial_stock > 0
"""
_AUDIT_MOVEMENTS = """
INSERT INTO audit_logs (tenant_id, user_id, ip_address, action, entity_type, entity_id,
                        old_value, new_value)
SELECT :tenant_id, :user_id, CAST(:ip AS inet), :action, 'stock', product_id,
       jsonb_build_object('current_stock', '0.000'),
       jsonb_build_object('current_stock', initial_stock::text, 'movement_type', 'GİRİŞ',
                          'quantity', initial_stock::text)
FROM import_products WHERE is_new AND initial_stock > 0
"""
# Boş hücre "değiştirme" demektir; yalnızca gerçekten değişen alanlar kaydedilir.
_AUDIT_CHANGES = """
INSERT INTO audit_logs (tenant_id, user_id, ip_address, action, entity_type, entity_id,
                        old_value, new_value)
SELECT :tenant_id, :user_id, CAST(:ip AS inet), :action, 'product', p.id,
       jsonb_object_agg(f.field, f.old), jsonb_object_agg(f.field, f.new)
FROM import_products s
JOIN products p ON p.id = s.product_id
CROSS JOIN LATERAL (VALUES
  ('barcode', p.barcode, s.barcode),
  ('name', p.name, s.name),
  ('category', p.category, s.category),
  ('unit', p.unit, s.unit),
  ('min_stock_threshold', p.min_stock_threshold::text, s.min_stock_threshold::text),
  ('safety_stock', p.safety_stock::text, s.safety_stock::text),
  ('lead_time_days', p.lead_time_days::text, s.lead_time_days::text),
  ('unit_cost', p.unit_cost::text, s.unit_cost::text)
) AS f(field, old, new)
WHERE NOT s.is_new AND s.error IS NULL AND f.new IS NOT NULL AND f.new IS DISTINCT FROM f.old
GROUP BY p.id
"""
_UPDATE_PRODUCTS = """
UPDATE products p SET
  barcode = COALESCE(s.barcode, p.barcode),
  name = COALESCE(s.name, p.name),
  category = COALESCE(s.category, p.category),
  unit = COALESCE(s.unit, p.unit),
  min_stock_threshold = COALESCE(s.min_stock_threshold, p.min_stock_threshold),
  safety_stock = COALESCE(s.safety_stock, p.safety_stock),
  lead_time_days = COALESCE(s.lead_time_days, p.lead_time_days),
  unit_cost = COALESCE(s.unit_cost, p.unit_cost),
  updated_at = now()
FROM import_products s
WHERE p.id = s.product_id AND NOT s.is_new AND s.error IS NULL AND (
  s.barcode IS DISTINCT FROM p.barcode AND s.barcode IS NOT NULL
  OR s.name <> p.name
  OR s.category IS DISTINCT FROM p.category AND s.category IS NOT NULL
  OR s.unit <> p.unit
  OR s.min_stock_threshold <> p.min_stock_threshold
  OR s.safety_stock <> p.safety_stock
  OR s.lead_time_days IS DISTINCT FROM p.lead_time_days AND s.lead_time_days IS NOT NULL
  OR s.unit_cost IS DISTINCT FROM p.unit_cost AND s.unit_cost IS NOT NULL)
RETURNING 1
"""
_COUNTS = """
SELECT count(*) FILTER (WHERE is_new),
       count(*) FILTER (WHERE NOT is_new AND error IS NULL),
       count(*) FILTER (WHERE error IS NOT NULL),
       count(*) FILTER (WHERE NOT is_new AND error IS NULL AND initial_stock IS NOT NULL)
FROM import_products
"""
_ERRORS = """
SELECT line, error_column, error FROM import_products
WHERE error IS NOT NULL ORDER BY line LIMIT :limit
"""
_IGNORED_STOCK = """
SELECT line FROM import_products
WHERE NOT is_new AND error IS NULL AND initial_stock IS NOT NULL ORDER BY line LIMIT :limit
"""


async def apply_products(session: AsyncSession, actor: Actor, report: ImportReport) -> None:
    async def run(statement: str, **values: object) -> None:
        await session.execute(text(statement), values)

    tenant: dict[str, UUID] = {"tenant_id": actor.tenant_id}
    who = tenant | {"user_id": actor.user_id}
    audit: dict[str, object] = who | {"ip": str(actor.ip_address) if actor.ip_address else None}

    await run("CREATE INDEX ON import_products (sku)")
    await run("ANALYZE import_products")
    await run(_LOCK_EXISTING)
    await run(_MATCH_EXISTING)
    await run(_REJECT_MISSING_NAME)
    await run(_REJECT_USED_BARCODE)
    await run(_ASSIGN_NEW_IDS)
    await run("ANALYZE import_products")

    # Önce mevcut ürünler: bıraktıkları değerler değil, son hâlleri benzersizlik için geçerlidir.
    await run(_AUDIT_CHANGES, **audit, action=AuditAction.PRODUCT_UPDATE.value)
    updated = len((await session.execute(text(_UPDATE_PRODUCTS))).all())
    await run(_INSERT_PRODUCTS, **tenant)
    await run(_AUDIT_NEW, **audit, action=AuditAction.PRODUCT_CREATE.value)
    await run(_INSERT_MOVEMENTS, **who)
    await run(_AUDIT_MOVEMENTS, **audit, action=AuditAction.STOCK_MOVEMENT.value)

    created, existing, rejected, ignored = (await session.execute(text(_COUNTS))).one()
    report.created_count = created
    report.updated_count = updated
    report.unchanged_count = existing - updated
    report.error_count += rejected
    report.warning_count += ignored
    limit = {"limit": MAX_REPORTED}
    for line, column, message in await session.execute(text(_ERRORS), limit):
        report.errors.append(Issue(line, column, message))
    for line in await session.scalars(text(_IGNORED_STOCK), limit):
        message = "Kayıtlı ürün: başlangıç stoğu yok sayıldı"
        report.warnings.append(Issue(line, "baslangic_stogu", message))
