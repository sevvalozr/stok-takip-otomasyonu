import hashlib
import math
from uuid import uuid4

from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.core.redis import get_redis

WINDOW_MS = 60_000
AUTH_LIMIT = 5
API_LIMIT = 120
EXPORT_LIMIT = 20  # dosya üretmek işlemciyi kullanır
IMPORT_LIMIT = 20  # önizlemeler de sayılır; firma başına aynı anda tek aktarım çalışır

TOO_MANY_REQUESTS = "Çok fazla istek gönderildi. Lütfen daha sonra tekrar deneyin."
UNAVAILABLE = "Hizmet geçici olarak kullanılamıyor. Lütfen daha sonra tekrar deneyin."

# Kayan pencere: tek adımda çalışır, eşzamanlı istekler sınırı aşamaz.
# İzin verilirse 0, verilmezse beklenecek milisaniyeyi döndürür.
_SLIDING_WINDOW = """
local time = redis.call('TIME')
local now = time[1] * 1000 + math.floor(time[2] / 1000)
local window = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return math.max(1, oldest[2] + window - now)
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return 0
"""


class RateLimitUnavailableError(Exception):
    """Sayaçlara ulaşılamadı."""


async def hit(scope: str, identity: str, limit: int, window_ms: int = WINDOW_MS) -> int:
    """İsteği sayar; izin varsa 0, yoksa beklenecek saniyeyi döndürür."""
    # Kimlik (IP, e-posta) Redis'e açık yazılmaz.
    key = f"rate:{scope}:{hashlib.sha256(identity.encode()).hexdigest()}"
    try:
        wait_ms = await get_redis().eval(_SLIDING_WINDOW, 1, key, window_ms, limit, uuid4().hex)
    except (RedisError, OSError) as error:
        raise RateLimitUnavailableError(type(error).__name__) from error
    return math.ceil(int(wait_ms) / 1000)


async def enforce_limit(scope: str, identity: str, limit: int) -> None:
    """Sınır aşılırsa 429, sayaçlara ulaşılamazsa 503 döndürür."""
    try:
        retry_after = await hit(scope, identity, limit)
    except RateLimitUnavailableError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, UNAVAILABLE) from error
    if retry_after:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            TOO_MANY_REQUESTS,
            headers={"Retry-After": str(retry_after)},
        )


async def enforce_account_limit(scope: str, company_slug: str, email: str) -> None:
    """Farklı IP'lerden tek hesaba yapılan denemeleri sınırlar; hesap var olmasa da sayar."""
    await enforce_limit(f"account:{scope}", f"{company_slug}|{email}", AUTH_LIMIT)
