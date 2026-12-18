"""Counts required by the HR Manager overview, without AI or business writes."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlactive import DBConnection
from sqlalchemy import Row, case, distinct, func, select

from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.email_cv.models import CandidateEmail, GmailCvImport
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.recruitment_sessions.progress import (
    accepted_hires,
    deadline_status,
    deadline_window,
)
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

_URGENT_DAYS = 2
_TERMINAL = (
    CvStatus.ARCHIVED,
    CvStatus.CV_FAILED,
    CvStatus.INTERVIEW_FAILED,
    CvStatus.HIRED,
)


def session_counts(
    rows: Sequence[Row], now: datetime
) -> tuple[int, set[UUID], set[UUID]]:
    near, urgent = set(), set()
    unassigned = 0
    for row in rows:
        if (
            not row.hr_id
            or not row.is_active
            or row.deleted_at is not None
            or row.role != Role.HR
        ):
            unassigned += 1
        # Dashboard tasks cover intake deadlines as well as hiring deadlines.
        # Only the latter contribute to allocation SLA pressure.
        missing = row.headcount - row.accepted
        windows = (
            deadline_status(row.sla_due_at, now, missing),
            deadline_window(row.application_deadline, now),
        )
        if any(windows):
            near.add(row.id)
        if 'overdue' in windows or 'urgent' in windows:
            urgent.add(row.id)
    return unassigned, near, urgent


async def workload_counts(conn: DBConnection, now: datetime) -> list[dict]:
    tasks = []

    def add(kind: str, label: str, count: int, priority: int, destination: str) -> None:
        if count:
            tasks.append(
                {
                    'kind': kind,
                    'label': label,
                    'count': count,
                    'priority': priority,
                    'destination': destination,
                }
            )

    async with conn.async_sessionmaker() as db:
        jds = (
            await db.execute(
                select(JobDescriptionModel.status, func.count(JobDescriptionModel.id))
                .where(
                    JobDescriptionModel.status.in_(('PENDING_COMPLETION', 'COMPLETED'))
                )
                .group_by(JobDescriptionModel.status)
            )
        ).all()
        jd_counts = dict(jds)
        add(
            'JD_PENDING_COMPLETION',
            'JD chờ hoàn thiện',
            jd_counts.get('PENDING_COMPLETION', 0),
            2,
            'requests',
        )
        add(
            'JD_PENDING_APPROVAL',
            'JD chờ phê duyệt',
            jd_counts.get('COMPLETED', 0),
            2,
            'requests',
        )
        hires = accepted_hires().subquery()
        sessions = (
            await db.execute(
                select(
                    RecruitmentSessionModel.id,
                    RecruitmentSessionModel.application_deadline,
                    RecruitmentSessionModel.sla_due_at,
                    RecruitmentSessionModel.headcount,
                    func.coalesce(hires.c.accepted, 0).label('accepted'),
                    UserModel.id.label('hr_id'),
                    UserModel.is_active,
                    UserModel.deleted_at,
                    UserModel.role,
                )
                .select_from(RecruitmentSessionModel)
                .outerjoin(hires, hires.c.sid == RecruitmentSessionModel.id)
                .outerjoin(
                    UserModel, UserModel.id == RecruitmentSessionModel.assigned_hr_id
                )
                .where(RecruitmentSessionModel.status == 'OPEN')
            )
        ).all()
        unassigned, near, urgent = session_counts(sessions, now)
        add(
            'HR_ASSIGNMENT_REQUIRED',
            'Phiên cần phân công HR',
            unassigned,
            1,
            'positions',
        )
        add(
            'SESSION_DEADLINE',
            'Phiên gần / quá hạn',
            len(near),
            1 if urgent else 2,
            'positions',
        )

        eligible = (
            CvModel.deleted_at.is_(None)
            & CandidateModel.deleted_at.is_(None)
            & CvModel.status.not_in(_TERMINAL)
        )
        scope = RecruitmentSessionModel.status == 'OPEN'
        eligible_file = GmailCvImport.id.is_(None) | GmailCvImport.intake_status.in_(
            ('PENDING_REVIEW', 'ACCEPTED')
        )
        queue = (
            (GmailCvImport.intake_status == 'PENDING_REVIEW')
            | (
                (GmailCvImport.intake_status == 'ACCEPTED')
                & (GmailCvImport.screening_result == 'PENDING')
            )
            | (
                eligible_file
                & CvFileModel.processing_status.in_(
                    (CvProcessingStatus.FAILED, CvProcessingStatus.REVIEW_REQUIRED)
                )
            )
        )
        queue_sessions = set(
            (
                await db.scalars(
                    select(distinct(CvModel.recruitment_session_id))
                    .join(
                        RecruitmentSessionModel,
                        RecruitmentSessionModel.id == CvModel.recruitment_session_id,
                    )
                    .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                    .outerjoin(
                        GmailCvImport,
                        (GmailCvImport.cv_id == CvModel.id)
                        & (
                            GmailCvImport.recruitment_session_id
                            == CvModel.recruitment_session_id
                        ),
                    )
                    .outerjoin(CvFileModel, CvFileModel.cv_id == CvModel.id)
                    .where(scope, eligible, queue)
                )
            ).all()
        )
        add(
            'CV_QUEUE_ATTENTION',
            'Phiên có hồ sơ cần kiểm tra',
            len(queue_sessions),
            2 if queue_sessions & near else 3,
            'positions',
        )

        emails = (
            await db.execute(
                select(
                    RecruitmentSessionModel.id,
                    func.max(case((CandidateEmail.status == 'UNKNOWN', 1), else_=0)),
                )
                .join(
                    CandidateEmail,
                    CandidateEmail.session_id == RecruitmentSessionModel.id,
                )
                .where(scope, CandidateEmail.status.in_(('FAILED', 'UNKNOWN')))
                .group_by(RecruitmentSessionModel.id)
            )
        ).all()
        add(
            'EMAIL_ATTENTION',
            'Phiên có email cần kiểm tra',
            len(emails),
            1 if any(row[1] for row in emails) else 2,
            'positions',
        )

        # An interview-passed CV without an Offer is still pending preparation.
        offers = (
            await db.execute(
                select(
                    RecruitmentSessionModel.id, OfferModel.status, OfferModel.deadline
                )
                .select_from(RecruitmentSessionModel)
                .join(
                    CvModel,
                    CvModel.recruitment_session_id == RecruitmentSessionModel.id,
                )
                .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                .outerjoin(
                    OfferModel,
                    (OfferModel.cv_id == CvModel.id)
                    & (OfferModel.recruitment_session_id == RecruitmentSessionModel.id),
                )
                .where(
                    scope,
                    eligible,
                    OfferModel.status.in_(('PENDING_OFFER', 'OFFER_SET', 'OFFER_SENT'))
                    | (
                        OfferModel.id.is_(None)
                        & (CvModel.status == CvStatus.INTERVIEW_PASSED)
                    ),
                )
            )
        ).all()
        today = now.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()
        attention, overdue = set(), set()
        for row in offers:
            if row.status in (None, 'PENDING_OFFER', 'OFFER_SET'):
                attention.add(row.id)
            elif row.deadline is not None and row.deadline <= today + timedelta(
                days=_URGENT_DAYS
            ):
                attention.add(row.id)
                if row.deadline < today:
                    overdue.add(row.id)
        add(
            'OFFER_ATTENTION',
            'Phiên có Offer cần xử lý',
            len(attention),
            1 if overdue else 2,
            'offers',
        )
    return sorted(tasks, key=lambda task: (task['priority'], task['kind']))
