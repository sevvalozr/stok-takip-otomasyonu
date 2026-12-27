"""sayfalama indeksleri

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_tenant_id_created_at"), table_name="audit_logs")
    op.create_index(
        op.f("ix_audit_logs_tenant_id_created_at_id"),
        "audit_logs",
        ["tenant_id", "created_at", "id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sales_history_tenant_id_sale_date_id"),
        "sales_history",
        ["tenant_id", "sale_date", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_sales_history_tenant_id_sale_date_id"), table_name="sales_history")
    op.drop_index(op.f("ix_audit_logs_tenant_id_created_at_id"), table_name="audit_logs")
    op.create_index(
        op.f("ix_audit_logs_tenant_id_created_at"),
        "audit_logs",
        ["tenant_id", "created_at"],
        unique=False,
    )
