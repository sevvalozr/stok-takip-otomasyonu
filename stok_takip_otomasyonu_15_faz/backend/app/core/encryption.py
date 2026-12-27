import base64
import binascii
import os
import re
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_VERSION = "v1"
_KEY_BYTES = 32
_NONCE_BYTES = 12
_KEY_ID = re.compile(r"[A-Za-z0-9_-]{1,32}")


class DecryptionError(Exception):
    """Değer bozuk, değiştirilmiş, başka bir firmaya ait veya anahtarı bilinmiyor."""


class FieldCipher:
    """Hassas alanları AES-256-GCM ile şifreler.

    Çıktı: `v1.<anahtar kimliği>.<base64(nonce + şifreli metin)>`. Firma ve alan adı
    doğrulamaya katılır; değer başka firmaya veya alana kopyalanırsa çözülmez.
    """

    def __init__(self, keys: dict[str, bytes], active_key_id: str) -> None:
        self._ciphers = {key_id: AESGCM(key) for key_id, key in keys.items()}
        self._active_key_id = active_key_id

    @classmethod
    def from_config(cls, value: str) -> "FieldCipher":
        """`kimlik:base64,kimlik:base64` biçimini okur; ilk anahtar yazmak için kullanılır."""
        keys: dict[str, bytes] = {}
        for item in value.split(","):
            key_id, _, encoded = item.strip().partition(":")
            try:
                key = base64.b64decode(encoded, validate=True)
            except binascii.Error:
                key = b""
            if not _KEY_ID.fullmatch(key_id) or len(key) != _KEY_BYTES or key_id in keys:
                raise ValueError(
                    "Şifreleme anahtarları benzersiz kimlik:base64 biçiminde ve 32 bayt olmalıdır"
                )
            keys[key_id] = key
        return cls(keys, next(iter(keys)))

    @staticmethod
    def _context(key_id: str, tenant_id: UUID, field: str) -> bytes:
        return f"{_VERSION}|{key_id}|{tenant_id}|{field}".encode()

    def encrypt(self, value: str, *, tenant_id: UUID, field: str) -> str:
        key_id = self._active_key_id
        nonce = os.urandom(_NONCE_BYTES)
        sealed = self._ciphers[key_id].encrypt(
            nonce, value.encode(), self._context(key_id, tenant_id, field)
        )
        return f"{_VERSION}.{key_id}.{base64.b64encode(nonce + sealed).decode()}"

    def decrypt(self, token: str, *, tenant_id: UUID, field: str) -> str:
        try:
            version, key_id, encoded = token.split(".")
            raw = base64.b64decode(encoded, validate=True)
            if version != _VERSION:
                raise DecryptionError
            plain = self._ciphers[key_id].decrypt(
                raw[:_NONCE_BYTES], raw[_NONCE_BYTES:], self._context(key_id, tenant_id, field)
            )
        except (ValueError, KeyError, InvalidTag) as error:
            raise DecryptionError from error
        return plain.decode()
