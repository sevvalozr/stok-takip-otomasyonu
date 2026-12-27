"""gorev ve siparis

Revision ID: 0009
Revises: 0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "stok_app"
IS_CURRENT_TENANT = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    op.add_column("products", sa.Column("lead_time_days", sa.Integer(), nullable=True))
    op.add_column("products", sa.Column("unit_cost", sa.Numeric(14, 2), nullable=True))
    op.create_check_constraint(
        op.f("ck_products_lead_time_range"), "products", "lead_time_days BETWEEN 0 AND 365"
    )
    op.create_check_constraint(op.f("ck_products_unit_cost_positive"), "products", "unit_cost > 0")
    op.create_table(
        "background_tasks",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "forecast",
                name=op.f("ck_background_tasks_kind"),
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "queued",
                "running",
                "completed",
                "failed",
                name=op.f("ck_background_tasks_status"),
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="queued",
            nullable=False,
        ),
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
        sa.Column("step", sa.String(30), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.String(300), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.CheckConstraint(
            "progress BETWEEN 0 AND 100", name=op.f("ck_background_tasks_progress_range")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_background_tasks_tenant_id_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_background_tasks_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_background_tasks")),
    )
    op.create_index(
        op.f("ix_background_tasks_tenant_id_kind"),
        "background_tasks",
        ["tenant_id", "kind"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )
    op.create_table(
        "reorder_settings",
        sa.Column("lead_time_days", sa.Integer(), server_default="7", nullable=False),
        sa.Column("order_cost", sa.Numeric(14, 2), nullable=True),
        sa.Column("holding_rate", sa.Numeric(5, 4), server_default="0.2", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        _timestamp("updated_at"),
        sa.CheckConstraint(
            "lead_time_days BETWEEN 0 AND 365", name=op.f("ck_reorder_settings_lead_time_range")
        ),
        sa.CheckConstraint("order_cost > 0", name=op.f("ck_reorder_settings_order_cost_positive")),
        sa.CheckConstraint(
            "holding_rate > 0 AND holding_rate <= 5",
            name=op.f("ck_reorder_settings_holding_rate_range"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_reorder_settings_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reorder_settings")),
        sa.UniqueConstraint("tenant_id", name=op.f("uq_reorder_settings_tenant_id")),
    )
    for table in ("background_tasks", "reorder_settings"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"USING ({IS_CURRENT_TENANT}) WITH CHECK ({IS_CURRENT_TENANT})"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_table("reorder_settings")
    op.drop_table("background_tasks")
    op.drop_constraint(op.f("ck_products_unit_cost_positive"), "products")
    op.drop_constraint(op.f("ck_products_lead_time_range"), "products")
    op.drop_column("products", "unit_cost")
    op.drop_column("products", "lead_time_days")
