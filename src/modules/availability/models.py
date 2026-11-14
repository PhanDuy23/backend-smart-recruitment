from datetime import date, datetime, time
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.persistence.orm import AppBase
from modules.users.infrastructure.persistence.models.orm import UserModel


class UserAvailabilityScheduleModel(AppBase):
    """Named availability bundle for a user (optionally tied to a recruitment session)."""

    __tablename__ = 'user_availability_schedules'
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name='schedule_status'),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey(UserModel.id, ondelete='RESTRICT'),
        index=True,
    )
    recruitment_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey('recruitment_sessions.id', ondelete='SET NULL'),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(
        String(64), server_default='Asia/Ho_Chi_Minh'
    )
    status: Mapped[str] = mapped_column(String(20), server_default='active')
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


class UserAvailabilitySlotModel(AppBase):
    __tablename__ = 'user_availability_slots'
    __table_args__ = (
        CheckConstraint('start_time < end_time', name='slot_time_order'),
        Index('ix_user_availability_slots_schedule_date', 'schedule_id', 'slot_date'),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    schedule_id: Mapped[UUID] = mapped_column(
        ForeignKey('user_availability_schedules.id', ondelete='CASCADE'),
        index=True,
    )
    slot_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )