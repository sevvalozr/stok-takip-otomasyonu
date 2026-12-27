from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.auth.dependencies import CurrentUser, StockEditor
from app.core.pagination import CursorQuery, Page
from app.schemas.stocks import AnyMovementRequest, MovementResponse, MovementResult
from app.services import stock_service

router = APIRouter(prefix="/products/{product_id}/movements", tags=["stocks"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def record_movement(
    user: StockEditor, product_id: UUID, body: AnyMovementRequest
) -> MovementResult:
    current_stock, movement = await stock_service.record_movement(user.actor, product_id, body)
    return MovementResult(
        current_stock=current_stock,
        movement=MovementResponse.model_validate(movement) if movement else None,
    )


@router.get("")
async def list_movements(
    user: CurrentUser, product_id: UUID, query: Annotated[CursorQuery, Query()]
) -> Page[MovementResponse]:
    movements, next_cursor = await stock_service.list_movements(user.tenant_id, product_id, query)
    items = [MovementResponse.model_validate(movement) for movement in movements]
    return Page(items=items, next_cursor=next_cursor)
