"""tahmin tablolari

Revision ID: 0008
Revises: 0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "stok_app"
IS_CURRENT_TENANT = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "forecast_models",
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("artifact", sa.LargeBinary(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_forecast_models_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_models")),
        sa.UniqueConstraint(
            "tenant_id", "version", name=op.f("uq_forecast_models_tenant_id_version")
        ),
    )
    op.create_table(
        "forecast_totals",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("lower_7", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("expected_7", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("upper_7", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("lower_30", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("expected_30", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("upper_30", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("lower_90", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("expected_90", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("upper_90", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("method", sa.String(length=30), nullable=False),
        sa.Column("low_confidence", sa.Boolean(), nullable=False),
        sa.Column("rmse", sa.Double(), nullable=True),
        sa.Column("wape", sa.Double(), nullable=True),
        sa.Column("mape", sa.Double(), nullable=True),
        sa.Column("model_version", sa.String(length=100), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "lower_30 <= expected_30 AND expected_30 <= upper_30",
            name=op.f("ck_forecast_totals_bounds_order_30"),
        ),
        sa.CheckConstraint(
            "lower_7 <= expected_7 AND expected_7 <= upper_7",
            name=op.f("ck_forecast_totals_bounds_order_7"),
        ),
        sa.CheckConstraint(
            "lower_90 <= expected_90 AND expected_90 <= upper_90",
            name=op.f("ck_forecast_totals_bounds_order_90"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["products.tenant_id", "products.id"],
            name=op.f("fk_forecast_totals_tenant_id_product_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_forecast_totals_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_totals")),
        sa.UniqueConstraint(
            "tenant_id", "product_id", name=op.f("uq_forecast_totals_tenant_id_product_id")
        ),
    )
    for table in ("forecast_totals", "forecast_models"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"USING ({IS_CURRENT_TENANT}) WITH CHECK ({IS_CURRENT_TENANT})"
        )
        # Kayıtlar değiştirilmez; yeni tahmin eskisinin yerine yazılır.
        op.execute(f"GRANT SELECT, INSERT, DELETE ON {table} TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_table("forecast_totals")
    op.drop_table("forecast_models")
