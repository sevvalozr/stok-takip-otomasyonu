from uuid import UUID

from fastapi import APIRouter, status

from app.auth.dependencies import CurrentUser, StockEditor
from app.schemas.tasks import TaskResponse
from app.services import task_service

router = APIRouter(tags=["tasks"])


@router.post("/forecasts/run", status_code=status.HTTP_202_ACCEPTED)
async def start_forecast(user: StockEditor) -> TaskResponse:
    """Tahmini arka planda başlatır; zaten sürüyorsa süren görevi döndürür."""
    return TaskResponse.model_validate(await task_service.start_forecast(user.actor))


@router.get("/tasks/{task_id}")
async def get_task(user: CurrentUser, task_id: UUID) -> TaskResponse:
    return TaskResponse.model_validate(await task_service.get_task(user.tenant_id, task_id))
