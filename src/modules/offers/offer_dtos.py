from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OfferStatus = Literal[
    'PENDING_OFFER',
    'OFFER_SET',
    'OFFER_SENT',
    'ACCEPTED',
    'REJECTED',
    'CANCELLED',
]

_TERMINAL_STATUSES = ('ACCEPTED', 'REJECTED', 'CANCELLED')
_EDITABLE_STATUSES = ('PENDING_OFFER', 'OFFER_SET', 'OFFER_SENT')


class OfferCreateRequest(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    cv_id: UUID
    salary_amount: str | None = Field(default=None, max_length=100)
    salary_numeric: Decimal | None = Field(default=None, ge=0)
    salary_currency: str = Field(default='VND', max_length=10)
    start_date: date | None = None
    deadline: date | None = None
    work_location: str | None = Field(default=None, max_length=255)
    contract_type: str | None = Field(default=None, max_length=50)
    probation_period: str | None = Field(default=None, max_length=50)
    note: str | None = None


class OfferUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    salary_amount: str | None = Field(default=None, max_length=100)
    salary_numeric: Decimal | None = Field(default=None, ge=0)
    salary_currency: str = Field(default='VND', max_length=10)
    start_date: date | None = None
    deadline: date | None = None
    work_location: str | None = Field(default=None, max_length=255)
    contract_type: str | None = Field(default=None, max_length=50)
    probation_period: str | None = Field(default=None, max_length=50)
    note: str | None = None


class OfferStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    status: OfferStatus
    rejection_reason: str | None = Field(default=None, max_length=2000)


class CandidateBrief(BaseModel):
    id: UUID
    full_name: str
    email: str | None = None
    phone_number: str | None = None


class OfferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cv_id: UUID
    candidate_id: UUID
    recruitment_session_id: UUID
    status: str
    salary_amount: str | None
    salary_numeric: Decimal | None
    salary_currency: str
    start_date: date | None
    deadline: date | None
    work_location: str | None
    contract_type: str | None
    probation_period: str | None
    note: str | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime
    candidate: CandidateBrief | None = None


class OfferMetricsResponse(BaseModel):
    session_id: UUID
    total: int
    pending: int
    set: int
    sent: int
    accepted: int
    rejected: int
    cancelled: int
