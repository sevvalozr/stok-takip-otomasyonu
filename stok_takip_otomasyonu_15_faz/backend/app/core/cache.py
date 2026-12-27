import asyncio
import logging
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from pydantic import BaseModel
from redis.exceptions import RedisError

from app.core.redis import get_redis

TTL_SECONDS = 60
_VERSION_TTL_SECONDS = 24 * 60 * 60
_logger = logging.getLogger(__name__)
_running: dict[str, asyncio.Task[BaseModel]] = {}


def _version_key(tenant_id: UUID) -> str:
    return f"tenant:{tenant_id}:version"


async def _get_version(tenant_id: UUID) -> str:
    key = _version_key(tenant_id)
    version = await get_redis().get(key)
    if version is None:
        await get_redis().set(key, uuid4().hex, nx=True, ex=_VERSION_TTL_SECONDS)
        version = await get_redis().get(key)
    return version.decode() if isinstance(version, bytes) else str(version)


async def cached[T: BaseModel](
    tenant_id: UUID, resource: str, params: str, model: type[T], load: Callable[[], Awaitable[T]]
) -> T:
    """Sonucu firmaya özel anahtarla saklar; Redis yoksa doğrudan `load` çalışır.

    Redis belleği giriş sayaçlarıyla ortaktır: `params` yalnızca az sayıda değer almalıdır.
    Sürüm sorgudan önce okunur; sorgu sürerken veri değişirse sonuç eski sürüme yazılır.
    """
    try:
        key = f"tenant:{tenant_id}:{resource}:{await _get_version(tenant_id)}:{params}"
        stored = await get_redis().get(key)
    except RedisError:
        return await load()
    if stored is not None:
        return model.model_validate_json(stored)

    async def load_and_store() -> BaseModel:
        result = await load()
        try:
            await get_redis().set(key, result.model_dump_json(), ex=TTL_SECONDS)
        except RedisError:
            _logger.warning("Önbelleğe yazılamadı")
        return result

    # Aynı anda gelen aynı istekler tek sorguyu bekler; biri iptal olursa diğerleri etkilenmez.
    task = _running.get(key)
    if task is None:
        task = asyncio.create_task(load_and_store())
        _running[key] = task
        task.add_done_callback(lambda _: _running.pop(key, None))
    result = await asyncio.shield(task)
    assert isinstance(result, model)
    return result


async def invalidate_tenant(tenant_id: UUID) -> None:
    """Yalnızca bu firmanın sonuçlarını geçersiz kılar; eski anahtarlar süresi dolunca silinir."""
    try:
        await get_redis().set(_version_key(tenant_id), uuid4().hex, ex=_VERSION_TTL_SECONDS)
    except RedisError:
        _logger.warning("Önbellek temizlenemedi; sonuçlar en fazla %s sn eski kalır", TTL_SECONDS)
