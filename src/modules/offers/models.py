from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.persistence.orm import AppBase


class OfferModel(AppBase):
    __tablename__ = 'offers'
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_OFFER','OFFER_SET','OFFER_SENT','ACCEPTED','REJECTED','CANCELLED')",
            name='offer_status',
        ),
        CheckConstraint(
            '(salary_numeric IS NULL OR salary_numeric >= 0)',
            name='offer_salary_numeric',
        ),
        # Một CV chỉ có duy nhất một bản ghi Offer.
        Index('uq_offers_cv_id', 'cv_id', unique=True),
        # Lọc danh sách & đếm metrics theo phiên tuyển dụng.
        Index('idx_offers_session_status', 'recruitment_session_id', 'status'),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='RESTRICT'), nullable=False
    )
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey('candidates.id', ondelete='RESTRICT'), nullable=False
    )
    recruitment_session_id: Mapped[UUID] = mapped_column(
        ForeignKey('recruitment_sessions.id', ondelete='RESTRICT'), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default='PENDING_OFFER', index=True
    )
    salary_amount: Mapped[str | None] = mapped_column(String(100), nullable=True)
    salary_numeric: Mapped[Decimal | None] = mapped_column(
        Numeric(15, 2), nullable=True
    )
    salary_currency: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default='VND'
    )
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    work_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    probation_period: Mapped[str | None] = mapped_column(String(50), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
