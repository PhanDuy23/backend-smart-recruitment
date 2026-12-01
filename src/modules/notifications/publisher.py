"""Idempotent publication in the existing business transaction."""

from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

import modules.notifications.realtime  # noqa: F401 - register transaction hooks
from modules.notifications.models import NotificationModel
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel
from shared.application.interfaces.notification_publisher import (
    NotificationEvent,
    NotificationPublisherABC,
)


def event_key(value: str) -> UUID:
    """Reuse a stable transition/attempt identity on retry."""
    return uuid5(NAMESPACE_URL, 'smart-recruitment:notification:' + value)


class NotificationPublisher(NotificationPublisherABC):
    async def publish(self, session: AsyncSession, event: NotificationEvent) -> int:
        roles = [Role(role) for role in event.recipient_roles]
        if not event.recipient_ids and not roles:
            return 0
        recipients = select(UserModel.id).where(
            UserModel.is_active.is_(True),
            UserModel.deleted_at.is_(None),
            or_(UserModel.id.in_(event.recipient_ids), UserModel.role.in_(roles)),
        )
        if event.actor_id is not None:
            recipients = recipients.where(UserModel.id != event.actor_id)
        ids = (await session.scalars(recipients)).all()
        if not ids:
            return 0
        if session.bind.dialect.name == 'postgresql':
            insert = pg_insert
        elif session.bind.dialect.name == 'sqlite':
            insert = sqlite_insert
        else:
            message = 'Notifications require PostgreSQL or SQLite.'
            raise RuntimeError(message)
        result = await session.execute(
            insert(NotificationModel)
            .values(
                [
                    {
                        'id': event_key(f'{event.event_id}:{recipient}'),
                        'recipient_id': recipient,
                        'actor_id': event.actor_id,
                        'event_id': event.event_id,
                        'event_type': event.event_type,
                        'title': event.title,
                        'message': event.message,
                        'resource_type': event.resource_type,
                        'resource_id': event.resource_id,
                        'context': event.metadata,
                    }
                    for recipient in ids
                ]
            )
            .on_conflict_do_nothing(index_elements=['event_id', 'recipient_id'])
            .returning(
                NotificationModel.id,
                NotificationModel.recipient_id,
                NotificationModel.event_type,
            )
        )
        inserted = result.all()
        pending = session.sync_session.info.setdefault(
            'notification_realtime_events', {}
        )
        transaction = (
            session.sync_session.get_nested_transaction()
            or session.sync_session.get_transaction()
        )
        entries = pending.setdefault(transaction, [])
        for notification_id, recipient_id, event_type in inserted:
            entries.append(
                (
                    recipient_id,
                    {
                        'type': 'notification.created',
                        'data': {
                            'id': str(notification_id),
                            'event_type': event_type,
                        },
                    },
                )
            )
        return len(inserted)
