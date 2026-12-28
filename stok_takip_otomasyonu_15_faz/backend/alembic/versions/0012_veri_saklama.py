"""veri saklama suresi

Denetim kayitlari degistirilemez kalir; yalnizca suresi dolanlarin silinmesine ve
IP adresinin bosaltilmasina izin verilir.

Revision ID: 0012
Revises: 0011
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP TRIGGER audit_logs_append_only ON audit_logs")
    op.execute(
        """
        CREATE FUNCTION protect_audit_log() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF OLD.created_at < now() - interval '90 days' THEN
            IF TG_OP = 'DELETE' THEN
              RETURN OLD;
            END IF;
            IF NEW.ip_address IS NULL
               AND to_jsonb(NEW) - 'ip_address' = to_jsonb(OLD) - 'ip_address' THEN
              RETURN NEW;
            END IF;
          END IF;
          RAISE EXCEPTION 'audit_logs kayitlari degistirilemez veya silinemez';
        END
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs "
        "FOR EACH ROW EXECUTE FUNCTION protect_audit_log()"
    )
    op.execute(
        "CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON audit_logs "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_log_change()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_logs_no_truncate ON audit_logs")
    op.execute("DROP TRIGGER audit_logs_append_only ON audit_logs")
    op.execute("DROP FUNCTION protect_audit_log()")
    op.execute(
        "CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_log_change()"
    )
