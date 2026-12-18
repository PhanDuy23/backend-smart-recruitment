"""Hiring progress shared by session responses, HR tasks and allocation."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, func, select

from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import RecruitmentSessionModel


def accepted_hires(session_ids: list[UUID] | Select | None = None) -> Select:
    """Count accepted CVs for a page of sessions, or the open portfolio by default."""
    cv = CvModel.__table__.c
    candidate = CandidateModel.__table__.c
    offer = OfferModel.__table__.c
    # The model enforces one offer per CV. Collapse identical legacy rows
    # without crediting conflicting decisions as a completed hire.
    accepted = (
        select(cv.recruitment_session_id.label('sid'), cv.id)
        .select_from(CvModel.__table__)
        .join(CandidateModel.__table__, candidate.id == cv.candidate_id)
        .join(
            OfferModel.__table__,
            (offer.cv_id == cv.id)
            & (offer.recruitment_session_id == cv.recruitment_session_id),
        )
        .where(cv.deleted_at.is_(None), candidate.deleted_at.is_(None))
        .group_by(cv.recruitment_session_id, cv.id)
        .having(
            func.count().filter(
                offer.status == 'ACCEPTED', offer.candidate_id == cv.candidate_id
            )
            == func.count()
        )
    )
    if session_ids is not None:
        accepted = accepted.where(cv.recruitment_session_id.in_(session_ids))
    else:
        sessions = RecruitmentSessionModel.__table__.c
        open_ids = select(sessions.id).where(sessions.status == 'OPEN')
        accepted = accepted.where(cv.recruitment_session_id.in_(open_ids))
    hires = accepted.subquery()
    return select(hires.c.sid, func.count().label('accepted')).group_by(hires.c.sid)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def deadline_window(due: datetime | None, now: datetime) -> str | None:
    if due is None:
        return None
    remaining = aware(due) - aware(now)
    if remaining < timedelta():
        return 'overdue'
    if remaining <= timedelta(days=2):
        return 'urgent'
    if remaining <= timedelta(days=5):
        return 'near'
    return None


def deadline_status(due: datetime | None, now: datetime, missing: int) -> str | None:
    return deadline_window(due, now) if missing > 0 else None
