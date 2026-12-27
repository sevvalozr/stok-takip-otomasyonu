"""ürün arama ve değiştirilemez stok hareketleri

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "stok_app"
OWNER_ROLE = "stok_owner"


def upgrade() -> None:
    op.execute("CREATE EXTENSION pg_trgm")
    # Son karakter (U+0307, birleşen nokta) karşılıksızdır; translate onu siler.
    op.execute(
        r"""
        CREATE FUNCTION normalize_search(value text) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE
        AS $$
          SELECT lower(translate(value,
            U&'İIıŞşĞğÜüÖöÇçÂâÎîÛû\0307',
            'iiissgguuooccaaiiuu'))
        $$
        """
    )
    op.add_column(
        "products",
        sa.Column(
            "search_text",
            sa.Text(),
            sa.Computed(
                "normalize_search(name || chr(10) || sku || chr(10) || COALESCE(barcode, ''))",
                persisted=True,
            ),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_products_search_text",
        "products",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # RLS altında LIKE koşulu trigram indeksini kullanamaz (operatör leakproof değildir).
    # Bu fonksiyon yalnızca oturumdaki firmanın ürün kimliklerini döndürür; ürün bilgileri
    # yine RLS altındaki tablodan okunmalıdır.
    op.execute(f"CREATE POLICY product_search ON products FOR SELECT TO {OWNER_ROLE} USING (true)")
    op.execute(
        r"""
        CREATE FUNCTION search_product_ids(
          p_query text, p_category text, p_limit integer, p_offset integer
        ) RETURNS SETOF uuid
        LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = ''
        AS $$
        DECLARE
          v_tenant uuid := NULLIF(current_setting('app.tenant_id', true), '')::uuid;
          v_query text := public.normalize_search(p_query);
          v_pattern text := '%' || regexp_replace(v_query, '([\\%_])', '\\\1', 'g') || '%';
        BEGIN
          RETURN QUERY
            SELECT p.id FROM public.products p
            WHERE p.tenant_id = v_tenant
              AND p.deleted_at IS NULL
              AND p.search_text LIKE v_pattern
              AND (p_category IS NULL OR p.category = p_category)
            ORDER BY
              upper(p_query) IN (upper(p.sku), upper(p.barcode)) IS TRUE DESC,
              p.name, p.id
            LIMIT p_limit OFFSET p_offset;
        END
        $$
        """
    )
    signature = "search_product_ids(text, text, integer, integer)"
    op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {APP_ROLE}")

    # Hareketler değiştirilemez; ürünler yalnızca soft delete ile silinir.
    op.execute(f"REVOKE UPDATE, DELETE ON stock_movements FROM {APP_ROLE}")
    op.execute(f"REVOKE DELETE ON products FROM {APP_ROLE}")


def downgrade() -> None:
    op.execute(f"GRANT DELETE ON products TO {APP_ROLE}")
    op.execute(f"GRANT UPDATE, DELETE ON stock_movements TO {APP_ROLE}")
    op.execute("DROP FUNCTION search_product_ids(text, text, integer, integer)")
    op.execute("DROP POLICY product_search ON products")
    op.drop_index("ix_products_search_text", table_name="products")
    op.drop_column("products", "search_text")
    op.execute("DROP FUNCTION normalize_search(text)")
    op.execute("DROP EXTENSION pg_trgm")
