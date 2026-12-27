from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.auth.dependencies import AdminUser, CurrentUser, StockEditor
from app.core.pagination import Page
from app.schemas.products import (
    ProductCreateRequest,
    ProductQuery,
    ProductResponse,
    ProductUpdateRequest,
)
from app.services import product_service

router = APIRouter(prefix="/products", tags=["products"])


@router.get("")
async def list_products(
    user: CurrentUser, query: Annotated[ProductQuery, Query()]
) -> Page[ProductResponse]:
    products, next_cursor = await product_service.list_products(user.tenant_id, query)
    items = [ProductResponse.model_validate(product) for product in products]
    return Page(items=items, next_cursor=next_cursor)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_product(user: StockEditor, body: ProductCreateRequest) -> ProductResponse:
    product = await product_service.create_product(user.actor, body)
    return ProductResponse.model_validate(product)


@router.get("/{product_id}")
async def get_product(user: CurrentUser, product_id: UUID) -> ProductResponse:
    product = await product_service.get_product(user.tenant_id, product_id)
    return ProductResponse.model_validate(product)


@router.patch("/{product_id}")
async def update_product(
    user: StockEditor, product_id: UUID, body: ProductUpdateRequest
) -> ProductResponse:
    product = await product_service.update_product(user.actor, product_id, body)
    return ProductResponse.model_validate(product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(user: AdminUser, product_id: UUID) -> None:
    await product_service.delete_product(user.actor, product_id)
