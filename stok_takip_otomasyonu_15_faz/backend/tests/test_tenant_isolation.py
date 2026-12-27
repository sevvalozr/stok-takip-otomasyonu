from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import Table, delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.database import tenant_session
from app.models import Base, MovementType, Product, SalesHistory, StockMovement
from tests.factories import TenantData, create_tenant_data

pytestmark = pytest.mark.anyio

TABLES = Base.metadata.sorted_tables


@pytest.fixture
async def tenants(engine: AsyncEngine) -> tuple[TenantData, TenantData]:
    return await create_tenant_data(engine), await create_tenant_data(engine)


@pytest.mark.parametrize("table", TABLES, ids=lambda table: table.name)
async def test_tenant_reads_only_own_rows(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData], table: Table
) -> None:
    column = table.c.id if table.name == "tenants" else table.c.tenant_id
    for tenant in tenants:
        async with tenant_session(tenant.tenant_id, engine) as session:
            rows = (await session.scalars(select(column))).all()
        assert rows == [tenant.tenant_id]


async def test_cannot_update_or_delete_other_tenants_rows(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    attacker, victim = tenants
    async with tenant_session(attacker.tenant_id, engine) as session:
        updated = await session.scalars(
            update(Product)
            .where(Product.id == victim.product_id)
            .values(name="ele geçirildi")
            .returning(Product.id)
        )
        assert updated.all() == []
        deleted = await session.scalars(
            delete(SalesHistory)
            .where(SalesHistory.product_id == victim.product_id)
            .returning(SalesHistory.id)
        )
        assert deleted.all() == []

    async with tenant_session(victim.tenant_id, engine) as session:
        assert await session.scalar(select(Product.name)) == "Ürün"
        assert await session.scalar(select(func.count()).select_from(SalesHistory)) == 1


async def test_cannot_insert_for_other_tenant(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    attacker, victim = tenants
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(attacker.tenant_id, engine) as session:
            session.add(Product(tenant_id=victim.tenant_id, sku="SIZMA", name="x"))


async def test_cannot_move_own_row_to_other_tenant(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    attacker, victim = tenants
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(attacker.tenant_id, engine) as session:
            await session.execute(
                text("UPDATE sales_history SET tenant_id = :victim"),
                {"victim": victim.tenant_id},
            )


async def test_cannot_reference_other_tenants_product(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    attacker, victim = tenants
    with pytest.raises(IntegrityError, match="fk_stock_movements_tenant_id_product_id"):
        async with tenant_session(attacker.tenant_id, engine) as session:
            session.add(
                StockMovement(
                    tenant_id=attacker.tenant_id,
                    product_id=victim.product_id,
                    movement_type=MovementType.GIRIS,
                    quantity=Decimal(1),
                )
            )


async def test_no_tenant_context_returns_nothing_on_reused_connection(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    pid = select(func.pg_backend_pid())
    async with tenant_session(tenants[0].tenant_id, engine) as session:
        first_pid = await session.scalar(pid)

    async with AsyncSession(engine) as session:
        assert await session.scalar(pid) == first_pid
        for table in TABLES:
            count = await session.scalar(select(func.count()).select_from(table))
            assert count == 0, table.name


async def test_failed_transaction_rolls_back(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    tenant_id = tenants[0].tenant_id
    with pytest.raises(RuntimeError):
        async with tenant_session(tenant_id, engine) as session:
            session.add(Product(tenant_id=tenant_id, sku="GERI-AL", name="x"))
            await session.flush()
            raise RuntimeError

    async with tenant_session(tenant_id, engine) as session:
        assert (await session.scalars(select(Product.sku))).all() == ["AYNI-SKU"]


async def test_unknown_tenant_sees_nothing(
    engine: AsyncEngine, tenants: tuple[TenantData, TenantData]
) -> None:
    async with tenant_session(uuid4(), engine) as session:
        assert (await session.scalars(select(Product.id))).all() == []
