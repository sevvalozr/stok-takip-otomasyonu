from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Uuid, event, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import Session, UOWTransaction

from app.core.cache import invalidate_tenant
from app.core.config import get_settings
from app.models import Product, SalesHistory

TENANT_SETTING = "app.tenant_id"
CACHE_STALE = "cache_stale"


@event.listens_for(Session, "after_flush")
def _mark_cache_stale(session: Session, _: UOWTransaction) -> None:
    """Ürün, stok veya satış değişen her işlem, commit sonrası firmanın önbelleğini temizler."""
    changed = (*session.new, *session.dirty, *session.deleted)
    if any(isinstance(item, Product | SalesHistory) for item in changed):
        session.info[CACHE_STALE] = True


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_recycle=settings.db_pool_recycle_seconds,
        pool_pre_ping=True,
        hide_parameters=True,
    )


async def find_tenant_id(slug: str) -> UUID | None:
    """Girişten önce, firma kimliği henüz bilinmezken aktif firmayı koduyla bulur."""
    async with AsyncSession(get_engine()) as session:
        return await session.scalar(select(func.find_active_tenant_id(slug, type_=Uuid())))


@asynccontextmanager
async def tenant_session(
    tenant_id: UUID, engine: AsyncEngine | None = None
) -> AsyncIterator[AsyncSession]:
    """Tek transaction açar ve RLS'in kullandığı firma kimliğini yalnızca ona bağlar.

    Blok hatasız biterse commit, hata olursa rollback yapılır.
    """
    async with (
        AsyncSession(engine or get_engine(), expire_on_commit=False) as session,
        session.begin(),
    ):
        await session.execute(select(func.set_config(TENANT_SETTING, str(tenant_id), True)))
        yield session
    if session.info.get(CACHE_STALE):
        await invalidate_tenant(tenant_id)
