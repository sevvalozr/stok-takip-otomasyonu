from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    Base,
    CreatedAtMixin,
    IdMixin,
    TenantMixin,
    UpdatedAtMixin,
    text_enum,
)


class TaskKind(StrEnum):
    FORECAST = "forecast"


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


ACTIVE_TASK = text("status IN ('queued', 'running')")


class BackgroundTask(IdMixin, TenantMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Arka plan görevi; `updated_at` çalışan görevin yaşam sinyalidir."""

    __tablename__ = "background_tasks"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"]),
        CheckConstraint("progress BETWEEN 0 AND 100", name="progress_range"),
        # Firma başına aynı türden tek görev çalışır
        Index(None, "tenant_id", "kind", unique=True, postgresql_where=ACTIVE_TASK),
    )

    user_id: Mapped[UUID]
    kind: Mapped[TaskKind] = mapped_column(text_enum(TaskKind, "kind"))
    status: Mapped[TaskStatus] = mapped_column(
        text_enum(TaskStatus, "status"), server_default=TaskStatus.QUEUED.value
    )
    progress: Mapped[int] = mapped_column(server_default="0")
    step: Mapped[str | None] = mapped_column(String(30))
    attempts: Mapped[int] = mapped_column(server_default="0")
    error: Mapped[str | None] = mapped_column(String(300))
    finished_at: Mapped[datetime | None]
