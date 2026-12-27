import asyncio
from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import numpy as np
import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError

from app.database import find_tenant_id, tenant_session
from app.ml_engine.forecasting import run_forecast
from app.models import BackgroundTask, TaskStatus
from app.services import task_service
from app.services.task_service import run_forecast_task
from tests.auth_helpers import Account, add_user, register
from tests.test_forecasting import TODAY, data_from, threads

pytestmark = pytest.mark.anyio
__all__ = ["threads"]  # süreç yerine iş parçacığı kullanan ortak düzenek
Published = list[tuple[UUID, UUID, int]]


@pytest.fixture(autouse=True)
def published(monkeypatch: pytest.MonkeyPatch) -> Published:
    sent: Published = []
    monkeypatch.setattr(
        "app.services.task_service.publish_forecast", lambda *args: sent.append(args)
    )
    return sent


def _engine_returns(monkeypatch: pytest.MonkeyPatch, outcome: str | Exception | None) -> list[UUID]:
    calls: list[UUID] = []

    async def fake(tenant_id: UUID, on_progress: Callable[[str, int], None]) -> str | None:
        calls.append(tenant_id)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr("app.services.task_service.generate_forecasts", fake)
    return calls


async def _start(client: AsyncClient, user: Account) -> Response:
    return await client.post("/forecasts/run", headers=user.headers)


async def _status(client: AsyncClient, user: Account, task_id: object) -> dict[str, object]:
    response = await client.get(f"/tasks/{task_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


async def _age(user: Account, task_id: UUID, **values: object) -> None:
    tenant = await find_tenant_id(user.slug)
    assert tenant
    old = func.now() - task_service.STALE_AFTER - timedelta(seconds=5)
    async with tenant_session(tenant) as session:
        await session.execute(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id)
            .values(values | {"updated_at": old})
        )


async def test_task_lifecycle_permissions_and_isolation(
    client: AsyncClient, published: Published, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, other = await register(client), await register(client)
    analyst = await add_user(client, admin, "Analist")
    assert (await _start(client, analyst)).status_code == 403
    assert (await client.post("/forecasts/run")).status_code == 401

    started = await _start(client, admin)
    assert started.status_code == 202
    body = started.json()
    assert (body["status"], body["progress"]) == ("queued", 0)
    [(tenant, task, attempt)] = published
    assert (str(task), attempt) == (body["task_id"], 1)

    calls = _engine_returns(monkeypatch, "v1")
    assert await run_forecast_task(tenant, task, 1) is None
    assert await run_forecast_task(tenant, task, 1) is None  # yinelenen mesaj
    assert len(calls) == 1
    done = await _status(client, analyst, task)
    assert (done["status"], done["progress"], done["error"]) == ("completed", 100, None)
    assert done["finished_at"]
    assert (await client.get(f"/tasks/{task}", headers=other.headers)).status_code == 404
    assert (await _start(client, admin)).json()["task_id"] != str(task)


async def test_concurrent_starts_share_one_task(client: AsyncClient, published: Published) -> None:
    admin, other = await register(client), await register(client)
    responses = await asyncio.gather(*(_start(client, admin) for _ in range(10)))
    assert {response.status_code for response in responses} == {202}
    assert len({response.json()["task_id"] for response in responses}) == 1
    assert len(published) == 1
    # Bir firmanın görevi diğerini engellemez
    await _start(client, other)
    assert len(published) == 2


async def test_transient_errors_back_off_then_fail(
    client: AsyncClient, published: Published, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published
    _engine_returns(monkeypatch, OperationalError("SELECT gizli", {}, Exception("gizli")))
    delays = []
    for attempt in (1, 2, 3):
        delays.append(await run_forecast_task(tenant, task, attempt))
        state = await _status(client, admin, task)
        assert (state["status"], state["attempts"]) == ("queued", attempt)
    assert delays == [30, 60, 120]
    assert await run_forecast_task(tenant, task, 4) is None
    failed = await _status(client, admin, task)
    assert failed["status"] == "failed" and "gizli" not in str(failed["error"])


@pytest.mark.parametrize(
    ("outcome", "message"),
    [(ValueError("gizli"), "tamamlanamadı"), (None, "satış verisi yok")],
)
async def test_permanent_errors_are_not_retried(
    client: AsyncClient,
    published: Published,
    monkeypatch: pytest.MonkeyPatch,
    outcome: Exception | None,
    message: str,
) -> None:
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published
    _engine_returns(monkeypatch, outcome)
    assert await run_forecast_task(tenant, task, 1) is None
    failed = await _status(client, admin, task)
    assert failed["status"] == "failed" and message in str(failed["error"])


async def test_dead_worker_does_not_block_new_runs(
    client: AsyncClient, published: Published
) -> None:
    admin = await register(client)
    first = (await _start(client, admin)).json()["task_id"]
    await _age(admin, first, status=TaskStatus.RUNNING, attempts=1)
    second = (await _start(client, admin)).json()["task_id"]
    assert second != first
    assert (await _status(client, admin, first))["status"] == "failed"
    await _age(admin, second, status=TaskStatus.RUNNING)
    assert (await _status(client, admin, second))["status"] == "failed"


async def test_lost_message_is_sent_again(client: AsyncClient, published: Published) -> None:
    admin = await register(client)
    task = (await _start(client, admin)).json()["task_id"]
    await _age(admin, task, attempts=2)
    for _ in range(2):
        assert (await _start(client, admin)).json()["task_id"] == task
    assert [attempt for *_, attempt in published] == [1, 3]


async def test_unreachable_queue_is_reported(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise ConnectionError

    admin = await register(client)
    monkeypatch.setattr("app.services.task_service.publish_forecast", fail)
    assert (await _start(client, admin)).status_code == 503
    monkeypatch.setattr("app.services.task_service.publish_forecast", lambda *_: None)
    assert (await _start(client, admin)).status_code == 202


async def test_progress_and_heartbeat_reach_the_database(
    client: AsyncClient, published: Published, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.task_service._POLL_SECONDS", 0.01)
    monkeypatch.setattr("app.services.task_service._HEARTBEAT_SECONDS", 0.02)
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published

    async def read() -> tuple[object, ...]:
        async with tenant_session(tenant) as session:
            columns = (BackgroundTask.step, BackgroundTask.progress, BackgroundTask.updated_at)
            return tuple((await session.execute(select(*columns))).one())

    async def slow(_tenant: UUID, on_progress: Callable[[str, int], None]) -> str:
        on_progress("loading", 0)
        for _ in range(500):
            if (await read())[0] == "loading":
                break
            await asyncio.sleep(0.01)
        else:
            pytest.fail("İlk adım yazılmadı")
        on_progress("forecasting", 40)
        states = set()
        for _ in range(500):
            states.add(await read())
            if len([state for state in states if state[:2] == ("forecasting", 40)]) >= 2:
                break
            await asyncio.sleep(0.01)
        else:
            pytest.fail("İlerleme veya yaşam sinyali yazılmadı")
        return "v"

    monkeypatch.setattr("app.services.task_service.generate_forecasts", slow)
    assert await run_forecast_task(tenant, task, 1) is None
    assert (await _status(client, admin, task))["status"] == "completed"


@pytest.mark.parametrize("days", [45, 260])
def test_calculation_progress_only_moves_forward(days: int) -> None:
    seen: list[float] = []
    values = np.tile([5.0, 0, 3, 4, 6, 9, 1], 40)[:days]
    run_forecast(data_from({"a": values, "b": values}), TODAY, 2, seen.append)
    assert seen == sorted(seen) and seen[-1] == 1.0
    assert len(set(seen)) >= 5


async def test_duplicate_message_is_ignored_while_running(
    client: AsyncClient, published: Published, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published
    calls = []

    async def running(tenant_id: UUID, on_progress: Callable[[str, int], None]) -> str:
        calls.append(tenant_id)
        if len(calls) == 1:
            assert await run_forecast_task(tenant, task, 1) is None
        return "v"

    monkeypatch.setattr("app.services.task_service.generate_forecasts", running)
    await run_forecast_task(tenant, task, 1)
    assert calls == [tenant]


@pytest.mark.parametrize(
    ("outcome", "attempt", "expected"),
    [
        ("v1", 1, [("forecast_completed", {})]),
        (None, 1, [("forecast_failed", {"error": task_service._NO_SALES})]),
        (OSError("bağlantı"), 1, []),  # yeniden denenecek: henüz haber verilmez
        (OSError("bağlantı"), 4, [("forecast_failed", {"error": task_service._FAILED})]),
    ],
)
async def test_finished_task_notifies_once(
    client: AsyncClient,
    published: Published,
    monkeypatch: pytest.MonkeyPatch,
    outcome: str | Exception | None,
    attempt: int,
    expected: list[tuple[str, dict[str, str]]],
) -> None:
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published
    _engine_returns(monkeypatch, outcome)
    await run_forecast_task(tenant, task, attempt)
    await run_forecast_task(tenant, task, attempt)  # yinelenen mesaj
    items = (await client.get("/notifications", headers=admin.headers)).json()["items"]
    assert [(item["type"], item["data"]) for item in items] == expected


async def test_late_result_of_expired_task_is_not_announced(
    client: AsyncClient, published: Published, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await register(client)
    await _start(client, admin)
    [(tenant, task, _)] = published

    async def slow(tenant_id: UUID, on_progress: Callable[[str, int], None]) -> str:
        # Hesap sürerken yaşam sinyali kesilmiş ve görev kapatılmış
        await _age(admin, task)
        assert (await _status(client, admin, task))["status"] == "failed"
        return "v1"

    monkeypatch.setattr("app.services.task_service.generate_forecasts", slow)
    await run_forecast_task(tenant, task, 1)
    assert (await _status(client, admin, task))["status"] == "failed"
    response = await client.get("/notifications", headers=admin.headers)
    assert response.json()["items"] == []
