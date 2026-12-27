import anyio
from anyio import to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()  # Argon2id, RFC 9106 düşük bellek profili
_DUMMY_HASH = _hasher.hash("zamanlama farkını gizlemek için kullanılan değer")
# Her hash ~64 MiB kullanır; eşzamanlı hesap sayısı belleği korumak için sınırlıdır.
_limiter = anyio.CapacityLimiter(4)


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(_hasher.hash, password, limiter=_limiter)


async def verify_password(password: str, password_hash: str | None) -> bool:
    """Kullanıcı yoksa (None) da aynı süreyi harcar; hesap varlığı süreden anlaşılamaz."""

    def verify() -> bool:
        try:
            return _hasher.verify(password_hash or _DUMMY_HASH, password)
        except (VerificationError, InvalidHashError):
            return False

    matches = await to_thread.run_sync(verify, limiter=_limiter)
    return matches and password_hash is not None
