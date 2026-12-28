from functools import cached_property, lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.core.encryption import FieldCipher

ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_CONFIG = SettingsConfigDict(
    env_file=ROOT_DIR / ".env",
    env_file_encoding="utf-8",
    extra="ignore",
    # Hatalı ayarda gizli değerin hata mesajına yazılmasını önler
    hide_input_in_errors=True,
)


class Settings(BaseSettings):
    model_config = ENV_CONFIG

    app_name: str = "Stok Takip API"
    environment: Literal["development", "staging", "production"] = "development"

    database_url: SecretStr
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_pool_timeout_seconds: float = Field(default=10, gt=0)
    db_pool_recycle_seconds: int = Field(default=1800, gt=0)

    jwt_secret_key: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, gt=0)
    refresh_token_days: int = Field(default=7, gt=0)
    password_reset_minutes: int = Field(default=30, gt=0)

    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_starttls: bool = False
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str = "stok-takip@example.com"
    frontend_url: str = "http://localhost:3000"

    cors_origins: Annotated[tuple[str, ...], NoDecode] = ("http://localhost:3000",)
    redis_url: SecretStr
    field_encryption_keys: SecretStr

    # Üretimde API, arayüzle aynı alan adında bu yolun altındadır; Nginx yolu keserek iletir
    api_prefix: str = Field(default="", pattern=r"^(/[a-z0-9-]+)?$")
    api_workers: int = Field(default=1, ge=1, le=64)
    # X-Forwarded-For başlığına güvenilen tek adres; boşsa hiç okunmaz
    trusted_proxy: str = Field(default="", pattern=r"^[0-9a-fA-F.:]*$")
    sentry_dsn: SecretStr | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(origin.strip() for origin in value.split(",") if origin.strip())
        return value

    @field_validator("cors_origins")
    @classmethod
    def check_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        for origin in origins:
            parts = urlsplit(origin)
            is_exact = origin == f"{parts.scheme}://{parts.netloc}" and "*" not in origin
            if parts.scheme not in ("http", "https") or not parts.hostname or not is_exact:
                raise ValueError("CORS adresleri https://alan-adi biçiminde olmalıdır")
        return origins

    @field_validator("field_encryption_keys")
    @classmethod
    def check_encryption_keys(cls, value: SecretStr) -> SecretStr:
        FieldCipher.from_config(value.get_secret_value())
        return value

    @field_validator("sentry_dsn", "smtp_username", "smtp_password", mode="before")
    @classmethod
    def empty_is_none(cls, value: object) -> object:
        return value or None

    @model_validator(mode="after")
    def check_production(self) -> Self:
        """Geliştirme ayarlarıyla canlıya çıkılmasını önler."""
        if self.environment != "production":
            return self
        addresses = (self.frontend_url, *self.cors_origins)
        if any(not address.startswith("https://") for address in addresses):
            raise ValueError("Üretimde FRONTEND_URL ve CORS_ORIGINS https ile başlamalıdır")
        return self

    @cached_property
    def field_cipher(self) -> FieldCipher:
        return FieldCipher.from_config(self.field_encryption_keys.get_secret_value())


class MigrationSettings(BaseSettings):
    """Tablo sahibi rolün bağlantısı; API süreci bu ayarı yüklemez."""

    model_config = ENV_CONFIG

    migration_database_url: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()
