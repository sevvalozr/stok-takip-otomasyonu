import unicodedata

from pydantic import BaseModel, ConfigDict, Field, model_validator

_ALLOWED_CONTROLS = frozenset("\t\n\r")


def _has_forbidden_characters(value: object) -> bool:
    if isinstance(value, str):
        return any(
            unicodedata.category(char) in ("Cc", "Cs") and char not in _ALLOWED_CONTROLS
            for char in value
        )
    if isinstance(value, dict):
        return any(_has_forbidden_characters(item) for item in (*value.keys(), *value.values()))
    if isinstance(value, list):
        return any(_has_forbidden_characters(item) for item in value)
    return False


class StrictRequest(BaseModel):
    """Tüm istek gövdeleri ve query modelleri bundan türer."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def reject_control_characters(cls, data: object) -> object:
        if _has_forbidden_characters(data):
            raise ValueError("Kontrol karakterlerine izin verilmez")
        return data


class PageQuery(StrictRequest):
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=1_000_000)
