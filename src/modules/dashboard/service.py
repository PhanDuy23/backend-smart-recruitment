from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import and_, case, func, or_, select

from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.dashboard.queries import (
    count_when,
    cv_timestamp,
    paginate,
    pending,
    pending_by_session,
    valid_cvs,
)
from modules.email_cv.models import CandidateEmail
from modules.jobs.models import JobDescriptionModel, RecruitmentSessionModel
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

RECENT_DAYS = 7


def metadata(
    now: datetime, upcoming_days: int, screening_hours: int
) -> dict[str, object]:
    return {
        'generated_at': now,
        'timezone': 'Asia/Ho_Chi_Minh',
        'upcoming_days': upcoming_days,
        'screening_age_hours': screening_hours,
        'analysis_type': 'RULE_BASED',
    }


class HrManagerDashboardService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    async def overview(
        self, upcoming_days: int, screening_hours: int
    ) -> dict[str, object]:
        now = datetime.now(UTC)
        horizon, cutoff = (
            now + timedelta(days=upcoming_days),
            now - timedelta(hours=screening_hours),
        )
        rec = RecruitmentSessionModel
        cvs = valid_cvs()
        async with self.conn.async_sessionmaker() as db:
            sessions = (
                (
                    await db.execute(
                        select(
                            count_when(rec.status == 'OPEN').label('open'),
                            count_when(
                                and_(rec.status == 'OPEN', rec.sla_due_at < now)
                            ).label('sla_overdue'),
                            count_when(
                                and_(
                                    rec.status == 'OPEN',
                                    rec.sla_due_at >= now,
                                    rec.sla_due_at <= horizon,
                                )
                            ).label('sla_due_soon'),
                            count_when(
                                and_(
                                    rec.status == 'OPEN', rec.application_deadline < now
                                )
                            ).label('intake_deadline_passed'),
                            count_when(
                                and_(rec.status == 'OPEN', rec.assigned_hr_id.is_(None))
                            ).label('unassigned'),
                        )
                    )
                )
                .mappings()
                .one()
            )
            cv_counts = (
                (
                    await db.execute(
                        select(
                            func.count().label('total'),
                            count_when(
                                and_(
                                    cvs.c.created_at
                                    >= cv_timestamp(now - timedelta(days=RECENT_DAYS)),
                                    cvs.c.created_at <= cv_timestamp(now),
                                )
                            ).label('new_last_7_days'),
                            count_when(pending(cvs)).label('pending_screening'),
                            count_when(
                                and_(
                                    pending(cvs),
                                    cvs.c.created_at < cv_timestamp(cutoff),
                                )
                            ).label('aged_pending_screening'),
                            count_when(
                                and_(
                                    cvs.c.session_status == 'OPEN',
                                    cvs.c.processing_status
                                    == CvProcessingStatus.FAILED,
                                )
                            ).label('extraction_failed'),
                            count_when(
                                and_(
                                    cvs.c.session_status == 'OPEN',
                                    cvs.c.processing_status
                                    == CvProcessingStatus.REVIEW_REQUIRED,
                                )
                            ).label('extraction_review_required'),
                            count_when(
                                and_(
                                    cvs.c.session_status == 'OPEN',
                                    cvs.c.status == CvStatus.DRAFT,
                                )
                            ).label('draft_cvs'),
                        ).select_from(cvs)
                    )
                )
                .mappings()
                .one()
            )
            pending_jds = (
                await db.execute(
                    select(func.count())
                    .select_from(JobDescriptionModel)
                    .where(JobDescriptionModel.status == 'PENDING_COMPLETION')
                )
            ).scalar_one()
            mail = (
                (
                    await db.execute(
                        select(
                            count_when(CandidateEmail.status == 'FAILED').label(
                                'failed'
                            ),
                            count_when(CandidateEmail.status == 'UNKNOWN').label(
                                'unknown'
                            ),
                        )
                    )
                )
                .mappings()
                .one()
            )
        return {
            **metadata(now, upcoming_days, screening_hours),
            'sessions': dict(sessions),
            'cvs': dict(cv_counts),
            'jds_pending_completion': pending_jds,
            'emails': dict(mail),
            'definitions': {
                'pending_screening': 'CV DRAFT/ACTIVE, extract COMPLETED, phiên OPEN; loại intake INVALID và screening đã có kết quả ở bản nhập mới nhất, nếu có.',
                'aged_pending_screening': 'CV đang chờ sàng lọc, được tạo trước ngưỡng giờ; không phải thời gian nằm trong vòng sàng lọc.',
                'new_last_7_days': 'CV còn hiệu lực được tạo trong 7 ngày gần nhất, gồm upload và Gmail, không đếm file.',
                'hired': 'Chưa cung cấp chỉ số tuyển thành công; ACCEPTED không đồng nghĩa hired.',
            },
        }

    async def workload(
        self, page: int, page_size: int, screening_hours: int
    ) -> dict[str, object]:
        now = datetime.now(UTC)
        rec, user = RecruitmentSessionModel, UserModel
        sessions = (
            select(
                rec.assigned_hr_id.label('hr_id'), func.count().label('open_sessions')
            )
            .where(rec.status == 'OPEN')
            .group_by(rec.assigned_hr_id)
            .subquery()
        )
        cvs = valid_cvs()
        backlog = (
            select(
                cvs.c.assigned_hr_id.label('hr_id'),
                func.count().label('pending_cvs'),
                count_when(
                    cvs.c.created_at
                    < cv_timestamp(now - timedelta(hours=screening_hours))
                ).label('aged_pending_cvs'),
            )
            .where(pending(cvs))
            .group_by(cvs.c.assigned_hr_id)
            .subquery()
        )
        query = (
            select(
                user.id.label('hr_id'),
                user.fullname.label('hr_name'),
                user.email,
                user.is_active,
                func.coalesce(sessions.c.open_sessions, 0).label('open_sessions'),
                func.coalesce(backlog.c.pending_cvs, 0).label('pending_cvs'),
                func.coalesce(backlog.c.aged_pending_cvs, 0).label('aged_pending_cvs'),
            )
            .outerjoin(sessions, sessions.c.hr_id == user.id)
            .outerjoin(backlog, backlog.c.hr_id == user.id)
            .where(
                user.role == Role.HR,
                user.deleted_at.is_(None),
            )
            .order_by(
                func.coalesce(backlog.c.aged_pending_cvs, 0).desc(),
                func.coalesce(backlog.c.pending_cvs, 0).desc(),
                user.id,
            )
        )
        async with self.conn.async_sessionmaker() as db:
            result = await paginate(db, query, page, page_size)
        return {
            **result,
            'generated_at': now,
            'screening_age_hours': screening_hours,
            'note': 'Khối lượng hiện tại, không phải điểm hiệu suất hoặc kết luận HR quá tải.',
        }

    async def pending_cvs(
        self,
        page: int,
        page_size: int,
        screening_hours: int,
        session_id: UUID | None,
        hr_id: UUID | None,
        aged_only: bool,
    ) -> dict[str, object]:
        now = datetime.now(UTC)
        cvs = valid_cvs()
        query = (
            select(
                cvs.c.cv_id,
                cvs.c.session_id,
                cvs.c.assigned_hr_id,
                cvs.c.full_name,
                cvs.c.email,
                cvs.c.created_at,
                JobDescriptionModel.role.label('position'),
            )
            .join(
                RecruitmentSessionModel, RecruitmentSessionModel.id == cvs.c.session_id
            )
            .join(
                JobDescriptionModel,
                JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
            )
            .where(pending(cvs))
        )
        if session_id:
            query = query.where(cvs.c.session_id == session_id)
        if hr_id:
            query = query.where(cvs.c.assigned_hr_id == hr_id)
        if aged_only:
            query = query.where(
                cvs.c.created_at < cv_timestamp(now - timedelta(hours=screening_hours))
            )
        async with self.conn.async_sessionmaker() as db:
            result = await paginate(
                db, query.order_by(cvs.c.created_at, cvs.c.cv_id), page, page_size
            )
        return {**result, 'generated_at': now, 'screening_age_hours': screening_hours}

    async def alerts(
        self,
        page: int,
        page_size: int,
        upcoming_days: int,
        screening_hours: int,
        kind: str | None,
    ) -> dict[str, object]:
        now = datetime.now(UTC)
        horizon = now + timedelta(days=upcoming_days)
        rec, user = RecruitmentSessionModel, UserModel
        backlog = pending_by_session(now - timedelta(hours=screening_hours))
        rules = {
            'sla_overdue': (
                rec.sla_due_at < now,
                'HIGH',
                'Phiên đã quá SLA; kiểm tra tiến độ và CV đang chờ.',
            ),
            'sla_due_soon': (
                and_(rec.sla_due_at >= now, rec.sla_due_at <= horizon),
                'MEDIUM',
                'Phiên sắp đến SLA; rà soát công việc cần hoàn thành.',
            ),
            'intake_deadline_passed': (
                rec.application_deadline < now,
                'MEDIUM',
                'Hạn nhận CV đã qua nhưng phiên còn mở; kiểm tra kế hoạch tiếp nhận.',
            ),
            'intake_deadline_soon': (
                and_(
                    rec.application_deadline >= now, rec.application_deadline <= horizon
                ),
                'MEDIUM',
                'Sắp hết hạn nhận CV; kiểm tra nguồn hồ sơ.',
            ),
            'unassigned': (
                rec.assigned_hr_id.is_(None),
                'HIGH',
                'Phiên chưa có HR phụ trách.',
            ),
            'hr_unavailable': (
                and_(
                    rec.assigned_hr_id.is_not(None),
                    or_(
                        user.id.is_(None),
                        user.is_active.is_(False),
                        user.deleted_at.is_not(None),
                        user.role != Role.HR,
                    ),
                ),
                'HIGH',
                'Người phụ trách không còn là HR hoạt động; cần kiểm tra phân công.',
            ),
            'screening_backlog': (
                func.coalesce(backlog.c.aged_pending_cvs, 0) > 0,
                'MEDIUM',
                'Có CV đang chờ sàng lọc được tạo trước ngưỡng; kiểm tra danh sách cụ thể.',
            ),
        }
        query = (
            select(
                rec.id.label('session_id'),
                rec.intake_code,
                JobDescriptionModel.role.label('position'),
                rec.assigned_hr_id,
                user.fullname.label('hr_name'),
                rec.sla_due_at,
                rec.application_deadline,
                func.coalesce(backlog.c.pending_cvs, 0).label('pending_cvs'),
                func.coalesce(backlog.c.aged_pending_cvs, 0).label('aged_pending_cvs'),
                *[
                    case((rule[0], True), else_=False).label(name)
                    for name, rule in rules.items()
                ],
            )
            .join(JobDescriptionModel, JobDescriptionModel.id == rec.jd_id)
            .outerjoin(user, user.id == rec.assigned_hr_id)
            .outerjoin(backlog, backlog.c.session_id == rec.id)
            .where(
                rec.status == 'OPEN',
                rules[kind][0] if kind else or_(*(rule[0] for rule in rules.values())),
            )
            .order_by(
                case(
                    (rules['sla_overdue'][0], 0),
                    (or_(rules['unassigned'][0], rules['hr_unavailable'][0]), 1),
                    else_=2,
                ),
                func.coalesce(rec.sla_due_at, rec.application_deadline, rec.created_at),
                rec.id,
            )
        )
        async with self.conn.async_sessionmaker() as db:
            result = await paginate(db, query, page, page_size)
        for item in result['items']:
            item['alerts'] = [
                {'kind': name, 'severity': rule[1], 'recommendation': rule[2]}
                for name, rule in rules.items()
                if item.pop(name)
            ]
        return {
            **metadata(now, upcoming_days, screening_hours),
            **result,
            'note': 'Mỗi item là một phiên có cảnh báo; total là số phiên, không phải số cảnh báo. Không suy luận nguyên nhân bằng AI.',
        }
