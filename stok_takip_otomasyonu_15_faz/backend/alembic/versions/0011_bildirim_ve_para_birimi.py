"""bildirim turleri ve para birimi

Revision ID: 0011
Revises: 0010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_notifications_type"


def _allow(types: str) -> None:
    op.drop_constraint(op.f(NAME), "notifications")
    op.create_check_constraint(op.f(NAME), "notifications", f"type IN ({types})")


def upgrade() -> None:
    _allow("'low_stock', 'forecast_completed', 'forecast_failed'")
    op.add_column(
        "reorder_settings",
        sa.Column(
            "currency",
            sa.Enum(
                "TRY",
                "USD",
                "EUR",
                name=op.f("ck_reorder_settings_currency"),
                native_enum=False,
                create_constraint=True,
                length=3,
            ),
            server_default="TRY",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("reorder_settings", "currency")
    # Firma yalıtımı tablo sahibine de uygulanır; kapatılmazsa hiçbir satır silinmez
    op.execute("ALTER TABLE notifications NO FORCE ROW LEVEL SECURITY")
    op.execute("DELETE FROM notifications WHERE type <> 'low_stock'")
    op.execute("ALTER TABLE notifications FORCE ROW LEVEL SECURITY")
    _allow("'low_stock'")
