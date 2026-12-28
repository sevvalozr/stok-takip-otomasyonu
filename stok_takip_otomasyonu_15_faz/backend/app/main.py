from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import UnexpectedErrorMiddleware, register_error_handlers
from app.core.metrics import MetricsMiddleware
from app.core.monitoring import start_monitoring
from app.core.query import reject_unknown_query
from app.core.redis import get_redis
from app.database import get_engine
from app.middleware.body_limit import BodyLimitMiddleware
from app.middleware.compression import CompressionMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.routers import (
    audit_logs,
    auth,
    dashboard,
    forecasts,
    health,
    imports,
    notifications,
    products,
    purchase_orders,
    recommendations,
    sales,
    stocks,
    tasks,
    users,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await get_redis().aclose()
    await get_engine().dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    start_monitoring()
    is_production = settings.environment == "production"
    application = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        openapi_url=None if is_production else "/openapi.json",
    )

    # Son eklenen en dışta çalışır:
    # ölçüm > başlıklar > sıkıştırma > CORS > hatalar > hız sınırı > gövde sınırı
    application.add_middleware(BodyLimitMiddleware)
    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(UnexpectedErrorMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After", "Content-Disposition"],
    )
    application.add_middleware(CompressionMiddleware)
    application.add_middleware(SecurityHeadersMiddleware, hsts=is_production)
    application.add_middleware(MetricsMiddleware)

    register_error_handlers(application)
    application.include_router(health.router)
    protected = (
        auth,
        users,
        products,
        stocks,
        notifications,
        audit_logs,
        imports,
        dashboard,
        forecasts,
        tasks,
        recommendations,
        purchase_orders,
        sales,
    )
    for module in protected:
        application.include_router(module.router, dependencies=[Depends(reject_unknown_query)])
    return application


app = create_app()
