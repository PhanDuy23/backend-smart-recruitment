from datetime import UTC, datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Subquery

from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.email_cv.models import GmailCvImport
from modules.jobs.models import RecruitmentSessionModel


def valid_cvs() -> Subquery:
    """One row per CV, independent of Gmail imports and attachment counts."""
    latest = (
        select(GmailCvImport)
        .where(
            GmailCvImport.cv_id == CvModel.id,
            GmailCvImport.recruitment_session_id == CvModel.recruitment_session_id,
        )
        .order_by(GmailCvImport.imported_at.desc(), GmailCvImport.id.desc())
        .limit(1)
        .correlate(CvModel)
    )
    return (
        select(
            CvModel.id.label('cv_id'),
            CvModel.recruitment_session_id.label('session_id'),
            CvModel.status,
            CvModel.processing_status,
            CvModel.created_at,
            CandidateModel.full_name,
            CandidateModel.email,
            RecruitmentSessionModel.assigned_hr_id,
            RecruitmentSessionModel.status.label('session_status'),
            latest.with_only_columns(GmailCvImport.intake_status)
            .scalar_subquery()
            .label('intake_status'),
            latest.with_only_columns(GmailCvImport.screening_result)
            .scalar_subquery()
            .label('screening_result'),
        )
        .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
        .join(
            RecruitmentSessionModel,
            RecruitmentSessionModel.id == CvModel.recruitment_session_id,
        )
        .where(
            CvModel.deleted_at.is_(None),
            CandidateModel.deleted_at.is_(None),
            CvModel.status != CvStatus.ARCHIVED,
        )
        .subquery()
    )


def pending(cvs: Subquery) -> ColumnElement[bool]:
    return and_(
        cvs.c.session_status == 'OPEN',
        cvs.c.status.in_((CvStatus.DRAFT, CvStatus.ACTIVE)),
        cvs.c.processing_status == CvProcessingStatus.COMPLETED,
        func.coalesce(cvs.c.intake_status, '') != 'INVALID',
        func.coalesce(cvs.c.screening_result, 'PENDING') == 'PENDING',
    )


def count_when(condition: ColumnElement[bool]) -> ColumnElement[int]:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def cv_timestamp(value: datetime) -> datetime:
    """Match CV's legacy timestamp-without-timezone column, stored as UTC."""
    if CvModel.__table__.c.created_at.type.timezone:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def pending_by_session(cutoff: datetime) -> Subquery:
    cvs = valid_cvs()
    return (
        select(
            cvs.c.session_id,
            func.count().label('pending_cvs'),
            count_when(cvs.c.created_at < cv_timestamp(cutoff)).label(
                'aged_pending_cvs'
            ),
        )
        .where(pending(cvs))
        .group_by(cvs.c.session_id)
        .subquery()
    )


async def paginate(db, query: Select, page: int, page_size: int) -> dict[str, object]:  # noqa: ANN001
    total = (
        await db.execute(
            select(func.count()).select_from(query.order_by(None).subquery())
        )
    ).scalar_one()
    rows = (
        (await db.execute(query.offset((page - 1) * page_size).limit(page_size)))
        .mappings()
        .all()
    )
    return {
        'items': [dict(row) for row in rows],
        'total': total,
        'page': page,
        'page_size': page_size,
    }
