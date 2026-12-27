"""toplu aktarim

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "stok_app"
IS_CURRENT_TENANT = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def change_temporary_privilege(statement: str) -> None:
    op.execute(f"DO $$ BEGIN EXECUTE format('{statement}', current_database()); END $$")


def upgrade() -> None:
    op.create_table(
        "data_imports",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "products",
                "sales",
                name="kind",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("created_count", sa.Integer(), nullable=False),
        sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_data_imports_tenant_id_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_data_imports_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_imports")),
    )
    op.create_index(
        op.f("ix_data_imports_tenant_id_created_at"),
        "data_imports",
        ["tenant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_data_imports_tenant_id_file_hash"),
        "data_imports",
        ["tenant_id", "file_hash"],
        unique=True,
        postgresql_where=sa.text("kind = 'sales' AND created_count > 0"),
    )

    op.execute("ALTER TABLE data_imports ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE data_imports FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON data_imports "
        f"USING ({IS_CURRENT_TENANT}) WITH CHECK ({IS_CURRENT_TENANT})"
    )
    op.execute(f"GRANT SELECT, INSERT ON data_imports TO {APP_ROLE}")
    # RLS'li tabloya COPY yapılamaz; satırlar önce geçici tabloya yüklenir.
    change_temporary_privilege(f"GRANT TEMPORARY ON DATABASE %I TO {APP_ROLE}")


def downgrade() -> None:
    change_temporary_privilege(f"REVOKE TEMPORARY ON DATABASE %I FROM {APP_ROLE}")
    op.drop_index(
        op.f("ix_data_imports_tenant_id_file_hash"),
        table_name="data_imports",
        postgresql_where=sa.text("kind = 'sales' AND created_count > 0"),
    )
    op.drop_index(op.f("ix_data_imports_tenant_id_created_at"), table_name="data_imports")
    op.drop_table("data_imports")
