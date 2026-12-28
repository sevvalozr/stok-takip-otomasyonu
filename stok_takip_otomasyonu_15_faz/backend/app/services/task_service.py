import asyncio
import logging
from collections.abc import AsyncIterator
from concurrent.futures import BrokenExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID

from anyio import to_thread
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.metrics import FORECASTS
from app.database import tenant_session
from app.models import BackgroundTask, Notification, NotificationType, TaskKind, TaskStatus
from app.models.background_task import ACTIVE_TASK
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.errors import ConflictError, NotFoundError, UnavailableError
from app.services.forecast_service import generate_forecasts
from app.workers.celery_app import publish_forecast

RETRY_DELAYS = (30, 60, 120)
# En uzun yeniden deneme zincirinden (210 sn) uzun olmalıdır
STALE_AFTER = timedelta(minutes=5)
_HEARTBEAT_SECONDS = 15.0
_POLL_SECONDS = 1.0
_INTERRUPTED = "İşlem yarıda kesildi. Lütfen yeniden başlatın."
_NO_SALES = "Tahmin için satış verisi yok. Önce satışlarınızı yükleyin."
_FAILED = "Tahmin tamamlanamadı. Lütfen daha sonra yeniden deneyin."
_logger = logging.getLogger(__name__)


async def _expire_interrupted(session: AsyncSession) -> None:
    """Yaşam sinyali kesilen görev, işçisi öldüğü için bir daha bitemez."""
    await session.execute(
        update(BackgroundTask)
        .where(
            BackgroundTask.status == TaskStatus.RUNNING,
            BackgroundTask.updated_at < func.now() - STALE_AFTER,
        )
        .values(status=TaskStatus.FAILED, error=_INTERRUPTED, finished_at=func.now())
    )


async def start_forecast(actor: Actor) -> BackgroundTask:
    async with tenant_session(actor.tenant_id) as session:
        await _expire_interrupted(session)
        task = await session.scalar(
            insert(BackgroundTask)
            .values(tenant_id=actor.tenant_id, user_id=actor.user_id, kind=TaskKind.FORECAST)
            .on_conflict_do_nothing(index_elements=["tenant_id", "kind"], index_where=ACTIVE_TASK)
            .returning(BackgroundTask)
        )
        if task is not None:
            audit_service.record(session, actor, AuditAction.FORECAST_RUN, task.id)
        else:
            task = await session.scalar(
                select(BackgroundTask)
                .where(BackgroundTask.kind == TaskKind.FORECAST, ACTIVE_TASK)
                .with_for_update()
            )
            if task is None:
                raise ConflictError("Süren tahmin az önce bitti. Lütfen yeniden deneyin.")
            if task.status is TaskStatus.RUNNING or (
                task.updated_at > datetime.now(UTC) - STALE_AFTER
            ):
                return task
            # Uzun süredir bekliyor: mesaj kaybolmuş olabilir. Kaybolmadıysa fazlası yok sayılır.
            task.updated_at = datetime.now(UTC)
    try:
        await to_thread.run_sync(publish_forecast, actor.tenant_id, task.id, task.attempts + 1)
    except Exception as error:
        _logger.exception("Görev kuyruğa eklenemedi: %s", task.id)
        await _settle(actor.tenant_id, task.id, TaskStatus.FAILED, _FAILED)
        raise UnavailableError("Görev kuyruğuna ulaşılamıyor. Lütfen sonra deneyin.") from error
    return task


async def get_task(tenant_id: UUID, task_id: UUID) -> BackgroundTask:
    async with tenant_session(tenant_id) as session:
        await _expire_interrupted(session)
        task = await session.scalar(select(BackgroundTask).where(BackgroundTask.id == task_id))
    if task is None:
        raise NotFoundError("Görev bulunamadı.")
    return task


async def _claim(tenant_id: UUID, task_id: UUID, attempt: int) -> bool:
    """Aynı denemenin yinelenen mesajı ikinci kez çalışmaz."""
    async with tenant_session(tenant_id) as session:
        claimed = await session.scalar(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id, ACTIVE_TASK, BackgroundTask.attempts < attempt)
            .values(status=TaskStatus.RUNNING, attempts=attempt, progress=0, step=None, error=None)
            .returning(BackgroundTask.id)
        )
    return claimed is not None


async def _settle(
    tenant_id: UUID,
    task_id: UUID,
    status: TaskStatus,
    error: str | None = None,
    *,
    notify: bool = False,
) -> None:
    values: dict[str, object] = {"status": status, "error": error}
    if status is not TaskStatus.QUEUED:
        values["finished_at"] = func.now()
    if status is TaskStatus.COMPLETED:
        values["progress"] = 100
    async with tenant_session(tenant_id) as session:
        settled = await session.scalar(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id, ACTIVE_TASK)
            .values(values)
            .returning(BackgroundTask.id)
        )
        if notify and settled is not None:
            FORECASTS.labels(status.value).inc()
            completed = status is TaskStatus.COMPLETED
            session.add(
                Notification(
                    tenant_id=tenant_id,
                    type=NotificationType.FORECAST_COMPLETED
                    if completed
                    else NotificationType.FORECAST_FAILED,
                    is_urgent=False,
                    data={} if completed else {"error": error},
                )
            )


class _Progress:
    """Hesap iş parçacığı yazar, olay döngüsü okur."""

    def __init__(self) -> None:
        self.current: tuple[str | None, int] = (None, 0)

    def __call__(self, step: str, percent: int) -> None:
        self.current = (step, percent)


async def _report(tenant_id: UUID, task_id: UUID, progress: _Progress) -> None:
    loop = asyncio.get_running_loop()
    written, last = _Progress().current, loop.time()
    while True:
        await asyncio.sleep(_POLL_SECONDS)
        current = progress.current
        if current == written and loop.time() - last < _HEARTBEAT_SECONDS:
            continue
        try:
            async with tenant_session(tenant_id) as session:
                await session.execute(
                    update(BackgroundTask)
                    .where(BackgroundTask.id == task_id, ACTIVE_TASK)
                    .values(step=current[0], progress=current[1])
                )
        except Exception:
            _logger.warning("Görev ilerlemesi yazılamadı: %s", task_id)
        else:
            written, last = current, loop.time()


@asynccontextmanager
async def _reported(tenant_id: UUID, task_id: UUID) -> AsyncIterator[_Progress]:
    progress = _Progress()
    reporter = asyncio.create_task(_report(tenant_id, task_id, progress))
    try:
        yield progress
    finally:
        reporter.cancel()
        await asyncio.gather(reporter, return_exceptions=True)


def _is_transient(error: Exception) -> bool:
    if isinstance(error, DBAPIError) and error.connection_invalidated:
        return True
    return isinstance(
        error,
        OperationalError
        | InterfaceError
        | PoolTimeoutError
        # OSError bağlantı ve zaman aşımı hatalarını kapsar
        | OSError
        | BrokenExecutor
        | ConflictError,
    )


async def run_forecast_task(tenant_id: UUID, task_id: UUID, attempt: int) -> int | None:
    """Görevi işçide çalıştırır; yeniden denenecekse kaç saniye sonra olduğunu döndürür."""
    try:
        if not await _claim(tenant_id, task_id, attempt):
            return None
        async with _reported(tenant_id, task_id) as progress:
            version = await generate_forecasts(tenant_id, on_progress=progress)
        if version is None:
            await _settle(tenant_id, task_id, TaskStatus.FAILED, _NO_SALES, notify=True)
        else:
            await _settle(tenant_id, task_id, TaskStatus.COMPLETED, notify=True)
        return None
    except Exception as error:
        retry = _is_transient(error) and attempt <= len(RETRY_DELAYS)
        _logger.exception("Görev %s, deneme %s başarısız", task_id, attempt)
    try:
        await _settle(
            tenant_id,
            task_id,
            TaskStatus.QUEUED if retry else TaskStatus.FAILED,
            _FAILED,
            notify=not retry,
        )
    except Exception:
        # Veritabanı kapalı: sonraki deneme devralır, o da olmazsa yaşam sinyali kesilir.
        _logger.warning("Görev durumu yazılamadı: %s", task_id)
    return RETRY_DELAYS[attempt - 1] if retry else None
