from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncEngine

from app.database import tenant_session
from app.models import (
    AuditLog,
    BackgroundTask,
    DataImport,
    Forecast,
    ForecastModel,
    ForecastTotal,
    ImportKind,
    MovementType,
    Notification,
    NotificationType,
    PasswordResetToken,
    Product,
    RefreshToken,
    ReorderSettings,
    SalesHistory,
    StockMovement,
    TaskKind,
    Tenant,
    User,
    UserRole,
)


@dataclass(frozen=True)
class TenantData:
    tenant_id: UUID
    user_id: UUID
    product_id: UUID


async def create_tenant_data(engine: AsyncEngine) -> TenantData:
    """Firma ve her tabloda o firmaya ait birer kayıt oluşturur."""
    tenant_id = uuid4()
    day = date(2026, 1, 1)
    async with tenant_session(tenant_id, engine) as session:
        session.add(Tenant(id=tenant_id, name="Test", slug=f"test-{tenant_id.hex}"))
        await session.flush()
        user = User(
            tenant_id=tenant_id, email="ayni@example.com", password_hash="x", role=UserRole.ADMIN
        )
        product = Product(tenant_id=tenant_id, sku="AYNI-SKU", name="Ürün")
        session.add_all([user, product])
        await session.flush()
        owned = {"tenant_id": tenant_id, "product_id": product.id}
        session.add_all(
            [
                StockMovement(
                    **owned,
                    user_id=user.id,
                    movement_type=MovementType.GIRIS,
                    quantity=Decimal(5),
                ),
                SalesHistory(**owned, sale_date=day, quantity=Decimal(2)),
                Forecast(
                    **owned,
                    forecast_date=day,
                    lower_bound=Decimal(1),
                    expected_demand=Decimal(2),
                    upper_bound=Decimal(3),
                    model_version="test",
                ),
                ForecastTotal(
                    **owned,
                    start_date=day,
                    **{
                        f"{bound}_{days}": Decimal(1)
                        for bound in ("lower", "expected", "upper")
                        for days in (7, 30, 90)
                    },
                    method="test",
                    low_confidence=False,
                    model_version="test",
                ),
                ForecastModel(tenant_id=tenant_id, version="test", start_date=day, summary={}),
                DataImport(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    kind=ImportKind.SALES,
                    file_name="x.csv",
                    file_hash="x",
                    total_rows=1,
                    created_count=1,
                    updated_count=0,
                    error_count=0,
                ),
                BackgroundTask(tenant_id=tenant_id, user_id=user.id, kind=TaskKind.FORECAST),
                ReorderSettings(tenant_id=tenant_id),
                Notification(**owned, type=NotificationType.LOW_STOCK, is_urgent=False, data={}),
                RefreshToken(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    session_id=uuid4(),
                    token_hash=uuid4().hex,
                    expires_at=datetime.now(UTC),
                ),
                PasswordResetToken(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    token_hash=uuid4().hex,
                    expires_at=datetime.now(UTC),
                ),
                AuditLog(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    action="create",
                    entity_type="product",
                    entity_id=product.id,
                    new_value={"sku": "AYNI-SKU"},
                ),
            ]
        )
        return TenantData(tenant_id=tenant_id, user_id=user.id, product_id=product.id)
