from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update

from app.core.pagination import fetch_page
from app.database import tenant_session
from app.models import Notification
from app.schemas.notifications import NotificationQuery
from app.services.errors import NotFoundError


async def list_notifications(
    tenant_id: UUID, query: NotificationQuery
) -> tuple[Sequence[Notification], str | None]:
    statement = select(Notification)
    if query.unread:
        statement = statement.where(Notification.read_at.is_(None))
    async with tenant_session(tenant_id) as session:
        return await fetch_page(
            session, statement, query, [Notification.created_at, Notification.id]
        )


async def mark_all_read(tenant_id: UUID, user_id: UUID, until: datetime) -> None:
    """`until` sonrasında gelen, kullanıcının henüz görmediği bildirimler okunmamış kalır."""
    async with tenant_session(tenant_id) as session:
        await session.execute(
            update(Notification)
            .where(Notification.read_at.is_(None), Notification.created_at <= until)
            .values(read_at=datetime.now(UTC), read_by=user_id)
        )


async def mark_read(tenant_id: UUID, user_id: UUID, notification_id: UUID) -> Notification:
    async with tenant_session(tenant_id) as session:
        notification = await session.scalar(
            select(Notification).where(Notification.id == notification_id).with_for_update()
        )
        if notification is None:
            raise NotFoundError("Bildirim bulunamadı.")
        # İlk okuyan kişi korunur.
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            notification.read_by = user_id
        return notification
