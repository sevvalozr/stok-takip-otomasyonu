import asyncio

from alembic import context
from sqlalchemy import URL, Connection, make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import MigrationSettings
from app.models import Base


def get_url() -> URL:
    # Testler kendi veritabanının adresini attributes üzerinden verir.
    override = context.config.attributes.get("url")
    if isinstance(override, URL):
        return override
    return make_url(MigrationSettings().migration_database_url.get_secret_value())


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run() -> None:
    engine = create_async_engine(get_url(), poolclass=NullPool, hide_parameters=True)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Çevrimdışı (--sql) mod desteklenmiyor.")

asyncio.run(run())
