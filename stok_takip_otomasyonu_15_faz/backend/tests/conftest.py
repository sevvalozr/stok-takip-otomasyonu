import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx2 import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import MigrationSettings, get_settings
from app.core.redis import create_redis
from app.main import app
from tests.auth_helpers import Outbox

# Paralel test işçileri, LightGBM'in çok iş parçacığıyla işlemci için yarışmasın
os.environ.setdefault("OMP_NUM_THREADS", "2")

BACKEND_DIR = Path(__file__).resolve().parents[1]
# `pytest -n 4`: paralel çalışan her işçinin kendi veritabanı ve Redis alanı vardır.
WORKER = os.environ.get("PYTEST_XDIST_WORKER", "")
TEST_DATABASE = f"stok_takip_test_{WORKER}" if WORKER else "stok_takip_test"
TEST_REDIS_DATABASE = str(2 + int(WORKER.removeprefix("gw"))) if WORKER else "1"


def _test_url(url: str) -> URL:
    """Testler tabloları silip kurar; geliştirme veritabanına asla dokunmamalıdır."""
    return make_url(url).set(database=TEST_DATABASE)


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    owner_url = MigrationSettings().migration_database_url.get_secret_value()
    config.attributes["url"] = _test_url(owner_url)
    return config


@pytest.fixture(scope="session")
def migrated(alembic_config: Config) -> Config:
    """Şemayı ileri, geri ve tekrar ileri çalıştırarak temiz kurar."""
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    return alembic_config


@pytest.fixture
async def engine(migrated: Config, redis: Redis) -> AsyncIterator[AsyncEngine]:
    """Tek bağlantılı havuz: her oturum aynı bağlantıyı yeniden kullanır."""
    url = _test_url(get_settings().database_url.get_secret_value())
    test_engine = create_async_engine(url, pool_size=1, max_overflow=0, pool_timeout=5)
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
async def api_engine(migrated: Config, redis: Redis) -> AsyncIterator[AsyncEngine]:
    url = _test_url(get_settings().database_url.get_secret_value())
    test_engine = create_async_engine(url, pool_size=5, max_overflow=0, pool_timeout=5)
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> Outbox:
    box = Outbox()
    monkeypatch.setattr("app.auth.password_reset.send_email", box.send)
    return box


@pytest.fixture
async def redis(monkeypatch: pytest.MonkeyPatch, anyio_backend: str) -> AsyncIterator[Redis]:
    """Testler ayrı Redis veritabanı kullanır; her test sıfır sayaçla başlar."""
    url = make_url(get_settings().redis_url.get_secret_value()).set(database=TEST_REDIS_DATABASE)
    test_redis = create_redis(url.render_as_string(hide_password=False))
    await test_redis.flushdb()
    monkeypatch.setattr("app.core.rate_limit.get_redis", lambda: test_redis)
    monkeypatch.setattr("app.core.cache.get_redis", lambda: test_redis)
    yield test_redis
    await test_redis.aclose()


@pytest.fixture
async def client(
    api_engine: AsyncEngine, redis: Redis, outbox: Outbox, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    """API'yi test veritabanına bağlar; hiçbir test gerçek e-posta göndermez."""
    monkeypatch.setattr("app.database.get_engine", lambda: api_engine)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as http:
        yield http
