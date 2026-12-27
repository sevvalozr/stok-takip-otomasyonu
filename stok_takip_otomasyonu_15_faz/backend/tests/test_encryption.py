import base64
import os
from uuid import uuid4

import pytest

from app.core.encryption import DecryptionError, FieldCipher

TENANT = uuid4()


def key(key_id: str, size: int = 32) -> str:
    return f"{key_id}:{base64.b64encode(os.urandom(size)).decode()}"


def test_round_trip_and_unique_output() -> None:
    cipher = FieldCipher.from_config(key("k1"))
    first, second = (cipher.encrypt("149,90 ₺", tenant_id=TENANT, field="cost") for _ in "ab")
    assert first != second and "149" not in first
    assert cipher.decrypt(first, tenant_id=TENANT, field="cost") == "149,90 ₺"


def test_value_is_bound_to_tenant_and_field() -> None:
    cipher = FieldCipher.from_config(key("k1"))
    token = cipher.encrypt("10", tenant_id=TENANT, field="cost")
    with pytest.raises(DecryptionError):
        cipher.decrypt(token, tenant_id=uuid4(), field="cost")
    with pytest.raises(DecryptionError):
        cipher.decrypt(token, tenant_id=TENANT, field="discount")


def test_tampered_or_malformed_value_is_rejected() -> None:
    cipher = FieldCipher.from_config(key("k1"))
    prefix, encoded = cipher.encrypt("10", tenant_id=TENANT, field="cost").rsplit(".", 1)
    raw = bytearray(base64.b64decode(encoded))
    raw[-1] ^= 1
    tampered = f"{prefix}.{base64.b64encode(raw).decode()}"
    for token in (
        tampered,
        "",
        "10",
        "v1.k1.",
        "v1.k1.%%",
        f"v1.yok.{encoded}",
        f"v2.k1.{encoded}",
    ):
        with pytest.raises(DecryptionError):
            cipher.decrypt(token, tenant_id=TENANT, field="cost")


def test_key_rotation_keeps_old_values_readable() -> None:
    old, new = key("k1"), key("k2")
    token = FieldCipher.from_config(old).encrypt("10", tenant_id=TENANT, field="cost")
    rotated = FieldCipher.from_config(f"{new},{old}")
    assert rotated.decrypt(token, tenant_id=TENANT, field="cost") == "10"
    assert rotated.encrypt("10", tenant_id=TENANT, field="cost").startswith("v1.k2.")


@pytest.mark.parametrize(
    "value",
    ["", "k1:degistir", key("k1", 16), key(""), "k1", key("a.b")],
    ids=lambda value: f"uzunluk-{len(value)}",
)
def test_invalid_key_config_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        FieldCipher.from_config(value)
