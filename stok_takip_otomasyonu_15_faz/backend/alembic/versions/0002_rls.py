"""firma izolasyonu: RLS politikaları ve uygulama rolü yetkileri

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "stok_app"
# Ayar yoksa NULL döner; karşılaştırma hiçbir satırı seçmez.
CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"

# tablo: (firma sütunu, uygulama rolünün yetkileri)
TABLES: dict[str, tuple[str, str]] = {
    "tenants": ("id", "SELECT, INSERT, UPDATE"),
    "users": ("tenant_id", "SELECT, INSERT, UPDATE, DELETE"),
    "products": ("tenant_id", "SELECT, INSERT, UPDATE, DELETE"),
    "stock_movements": ("tenant_id", "SELECT, INSERT, UPDATE, DELETE"),
    "sales_history": ("tenant_id", "SELECT, INSERT, UPDATE, DELETE"),
    "forecasts": ("tenant_id", "SELECT, INSERT, UPDATE, DELETE"),
    "audit_logs": ("tenant_id", "SELECT, INSERT"),
}


def upgrade() -> None:
    for table, (column, privileges) in TABLES.items():
        condition = f"{column} = {CURRENT_TENANT}"
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"USING ({condition}) WITH CHECK ({condition})"
        )
        op.execute(f"GRANT {privileges} ON {table} TO {APP_ROLE}")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"REVOKE ALL ON {table} FROM {APP_ROLE}")
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
