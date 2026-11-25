from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core.persistence.orm import AppBase


class NotificationBase(DeclarativeBase):
    metadata = AppBase.metadata


class NotificationModel(NotificationBase):
    __tablename__ = 'notifications'
    __table_args__ = (
        UniqueConstraint(
            'event_id', 'recipient_id', name='uq_notifications_event_recipient'
        ),
        Index(
            'ix_notifications_recipient_created',
            'recipient_id',
            text('created_at DESC'),
            text('id DESC'),
        ),
        Index(
            'ix_notifications_unread',
            'recipient_id',
            postgresql_where=text('read_at IS NULL'),
            sqlite_where=text('read_at IS NULL'),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    recipient_id: Mapped[UUID] = mapped_column(
        ForeignKey('users.id', ondelete='CASCADE')
    )
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey('users.id', ondelete='SET NULL')
    )
    event_id: Mapped[UUID] = mapped_column()
    event_type: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    resource_type: Mapped[str] = mapped_column(String(40))
    resource_id: Mapped[UUID] = mapped_column()
    # Declarative reserves the attribute name "metadata".
    context: Mapped[dict] = mapped_column(
        'metadata', JSON().with_variant(JSONB, 'postgresql'), default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
