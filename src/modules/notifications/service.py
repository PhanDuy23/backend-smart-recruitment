from datetime import UTC, datetime
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import func, select, update

from modules.notifications.dtos import NotificationPage, NotificationResponse
from modules.notifications.models import NotificationModel as N


def serialize(row: N) -> NotificationResponse:
    def aware(value: datetime | None) -> datetime | None:
        return (
            value.replace(tzinfo=UTC)
            if value is not None and value.tzinfo is None
            else value
        )

    return NotificationResponse(
        id=row.id,
        actor_id=row.actor_id,
        event_type=row.event_type,
        title=row.title,
        message=row.message,
        resource_type=row.resource_type,
        resource_id=row.resource_id,
        metadata=row.context,
        created_at=aware(row.created_at),
        read_at=aware(row.read_at),
    )


class NotificationService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    async def listing(
        self,
        recipient_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        is_read: bool | None = None,
        event_type: str | None = None,
    ) -> NotificationPage:
        conditions = [N.recipient_id == recipient_id]
        if is_read is not None:
            conditions.append(
                N.read_at.is_not(None) if is_read else N.read_at.is_(None)
            )
        if event_type:
            conditions.append(N.event_type == event_type)
        generated_at = datetime.now(UTC)
        conditions.append(N.created_at <= generated_at)
        async with self.conn.async_sessionmaker() as session:
            total = await session.scalar(
                select(func.count()).select_from(N).where(*conditions)
            )
            rows = (
                await session.scalars(
                    select(N)
                    .where(*conditions)
                    .order_by(N.created_at.desc(), N.id.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
            return NotificationPage(
                items=[serialize(row) for row in rows],
                total=total,
                page=page,
                page_size=page_size,
                generated_at=generated_at,
            )

    async def unread_count(self, recipient_id: UUID) -> int:
        async with self.conn.async_sessionmaker() as session:
            return await session.scalar(
                select(func.count())
                .select_from(N)
                .where(N.recipient_id == recipient_id, N.read_at.is_(None))
            )

    async def read(
        self, recipient_id: UUID, identity: UUID
    ) -> NotificationResponse | None:
        async with self.conn.async_sessionmaker() as session, session.begin():
            row = (
                await session.execute(
                    update(N)
                    .where(N.id == identity, N.recipient_id == recipient_id)
                    .values(read_at=func.coalesce(N.read_at, datetime.now(UTC)))
                    .returning(N)
                )
            ).scalar_one_or_none()
            return serialize(row) if row else None

    async def read_all(self, recipient_id: UUID, before: datetime) -> int:
        async with self.conn.async_sessionmaker() as session, session.begin():
            result = await session.execute(
                update(N)
                .where(
                    N.recipient_id == recipient_id,
                    N.read_at.is_(None),
                    N.created_at <= before,
                )
                .values(read_at=datetime.now(UTC))
            )
            return result.rowcount
