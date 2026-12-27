from functools import lru_cache

from redis.asyncio import BlockingConnectionPool, Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

from app.core.config import get_settings


def create_redis(url: str) -> Redis:
    # Kısa süreler: Redis kapalıyken istekler uzun süre beklemez.
    # Havuz dolunca hata yerine sıra beklenir; aksi halde ani yük hız sınırını devre dışı bırakır.
    pool = BlockingConnectionPool.from_url(
        url,
        max_connections=50,
        timeout=5,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry=Retry(NoBackoff(), 1),
    )
    return Redis.from_pool(pool)


@lru_cache
def get_redis() -> Redis:
    return create_redis(get_settings().redis_url.get_secret_value())
