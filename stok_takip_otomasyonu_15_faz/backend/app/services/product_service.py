from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import BigInteger, Uuid, column, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import InvalidCursorError, decode_cursor, encode_cursor, fetch_page
from app.database import tenant_session
from app.models import Product
from app.schemas.products import ProductCreateRequest, ProductQuery, ProductUpdateRequest
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.errors import ConflictError, NotFoundError

MAX_SEARCH_OFFSET = 10_000
_UNIQUE_MESSAGES = {
    "ix_products_tenant_id_sku": "Bu SKU başka bir üründe kullanılıyor.",
    "ix_products_tenant_id_barcode": "Bu barkod başka bir üründe kullanılıyor.",
}


def _unique_conflict(error: IntegrityError) -> ConflictError | None:
    for index, message in _UNIQUE_MESSAGES.items():
        if index in str(error.orig):
            return ConflictError(message)
    return None


async def lock_product(session: AsyncSession, product_id: UUID) -> Product:
    """Silinmemiş ürünü kilitler; aynı ürüne yazan işlemler sıraya girer."""
    product = await session.scalar(
        select(Product)
        .where(Product.id == product_id, Product.deleted_at.is_(None))
        # FOR NO KEY UPDATE: tahmin kaydının yabancı anahtar kilidiyle çakışmaz
        .with_for_update(key_share=True)
    )
    if product is None:
        raise NotFoundError("Ürün bulunamadı.")
    return product


async def list_products(
    tenant_id: UUID, query: ProductQuery
) -> tuple[Sequence[Product], str | None]:
    if query.q is None:
        statement = select(Product).where(Product.deleted_at.is_(None))
        if query.category is not None:
            statement = statement.where(Product.category == query.category)
        if query.low_stock:
            statement = statement.where(Product.current_stock < Product.min_stock_threshold)
        async with tenant_session(tenant_id) as session:
            return await fetch_page(session, statement, query, [Product.id], descending=False)

    # Arama benzerliğe göre sıralanır; imleç bu yüzden satırı değil, sıra numarasını taşır.
    offset = decode_cursor(query.cursor, [int])[0] if query.cursor else 0
    if not 0 <= offset <= MAX_SEARCH_OFFSET:
        raise InvalidCursorError
    matches = (
        func.search_product_ids(query.q, query.category, query.limit + 1, offset)
        .table_valued(column("id", Uuid), with_ordinality="position", name="matches")
        .render_derived()
    )
    statement = (
        select(Product)
        .join(matches, matches.c.id == Product.id)
        .order_by(column("position", BigInteger))
    )
    async with tenant_session(tenant_id) as session:
        products = (await session.scalars(statement)).all()
    has_next = len(products) > query.limit and offset + query.limit <= MAX_SEARCH_OFFSET
    next_cursor = encode_cursor([offset + query.limit]) if has_next else None
    return products[: query.limit], next_cursor


async def get_product(tenant_id: UUID, product_id: UUID) -> Product:
    async with tenant_session(tenant_id) as session:
        product = await session.scalar(
            select(Product).where(Product.id == product_id, Product.deleted_at.is_(None))
        )
    if product is None:
        raise NotFoundError("Ürün bulunamadı.")
    return product


async def create_product(actor: Actor, data: ProductCreateRequest) -> Product:
    product = Product(tenant_id=actor.tenant_id, **data.model_dump())
    try:
        async with tenant_session(actor.tenant_id) as session:
            session.add(product)
            await session.flush()
            audit_service.record(
                session, actor, AuditAction.PRODUCT_CREATE, product.id, new=data.model_dump()
            )
    except IntegrityError as error:
        raise _unique_conflict(error) or error from error
    return product


async def update_product(actor: Actor, product_id: UUID, data: ProductUpdateRequest) -> Product:
    try:
        async with tenant_session(actor.tenant_id) as session:
            product = await lock_product(session, product_id)
            new = {
                field: value
                for field, value in data.model_dump(exclude_unset=True).items()
                if value != getattr(product, field)
            }
            if new:
                old = {field: getattr(product, field) for field in new}
                for field, value in new.items():
                    setattr(product, field, value)
                audit_service.record(
                    session, actor, AuditAction.PRODUCT_UPDATE, product_id, old=old, new=new
                )
    except IntegrityError as error:
        raise _unique_conflict(error) or error from error
    return product


async def delete_product(actor: Actor, product_id: UUID) -> None:
    async with tenant_session(actor.tenant_id) as session:
        product = await lock_product(session, product_id)
        if product.current_stock != 0:
            raise ConflictError("Stoğu sıfır olmayan ürün silinemez.")
        product.deleted_at = datetime.now(UTC)
        old = {field: getattr(product, field) for field in ProductCreateRequest.model_fields}
        audit_service.record(session, actor, AuditAction.PRODUCT_DELETE, product_id, old=old)
