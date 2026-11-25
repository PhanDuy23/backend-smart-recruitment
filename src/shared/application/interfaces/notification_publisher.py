"""Transactional notification contract shared by business modules."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class NotificationEvent:
    event_id: UUID
    event_type: str
    title: str
    message: str
    resource_type: str
    resource_id: UUID
    recipient_ids: tuple[UUID, ...] = ()
    recipient_roles: tuple[str, ...] = ()
    actor_id: UUID | None = None
    metadata: dict = field(default_factory=dict)


class NotificationPublisherABC(ABC):
    @abstractmethod
    async def publish(self, session: AsyncSession, event: NotificationEvent) -> int:
        """Write within the caller's transaction; never commit independently."""
        ...
