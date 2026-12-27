from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import TaskKind, TaskStatus


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: UUID = Field(validation_alias="id")
    kind: TaskKind
    status: TaskStatus
    progress: int = Field(description="Yüzde, 0-100. Yeniden denemede sıfırdan başlar")
    step: str | None = Field(description="loading, forecasting veya saving")
    attempts: int
    error: str | None
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
