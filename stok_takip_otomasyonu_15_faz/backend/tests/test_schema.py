import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.models import Base


def test_models_match_migrations(migrated: Config) -> None:
    command.check(migrated)


@pytest.mark.anyio
async def test_app_role_cannot_bypass_rls(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        row = (
            await connection.execute(
                text(
                    "SELECT rolname, rolsuper, rolbypassrls FROM pg_roles "
                    "WHERE rolname = current_user"
                )
            )
        ).one()
    assert tuple(row) == ("stok_app", False, False)


@pytest.mark.anyio
async def test_every_table_enforces_rls(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        rows = await connection.execute(
            text(
                "SELECT relname, relrowsecurity AND relforcerowsecurity FROM pg_class "
                "WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p') "
                "AND relname <> 'alembic_version'"
            )
        )
        enforced = {name: forced for name, forced in rows}
    assert enforced == dict.fromkeys(Base.metadata.tables, True)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "statement",
    [
        "ALTER TABLE products DISABLE ROW LEVEL SECURITY",
        "DROP POLICY tenant_isolation ON products",
        "UPDATE audit_logs SET action = 'x'",
        "DELETE FROM audit_logs",
        "UPDATE stock_movements SET quantity = 1",
        "DELETE FROM stock_movements",
        "DELETE FROM products",
        "TRUNCATE products CASCADE",
        "SET ROLE stok_owner",
    ],
)
async def test_app_role_lacks_privilege(engine: AsyncEngine, statement: str) -> None:
    with pytest.raises(DBAPIError, match="must be owner|permission denied"):
        async with engine.begin() as connection:
            await connection.execute(text(statement))
