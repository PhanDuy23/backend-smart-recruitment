"""Recruitment session management service."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlactive import DBConnection
from sqlalchemy import distinct, exists, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from modules.recruitment_sessions.dtos import (
    CreateSessionRequest,
    SessionCvItemResponse,
    SessionDetailResponse,
    SessionJdSummary,
    SessionResponse,
    SessionUserSummary,
    UpdateSessionRequest,
)
from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.recruitment_sessions.service import JdError
from modules.notifications.events import notify_session
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


def _format_experience(months: int | None) -> str:
    if not months or months <= 0:
        return 'Chưa có dữ liệu kinh nghiệm'
    if months < 12:
        return f'{months} tháng'
    years = months / 12
    if years == int(years):
        return f'{int(years)} năm'
    return f'{years:.1f} năm'


def _map_intake_status(intake_status: str | None) -> tuple[str, str]:
    st = (intake_status or '').upper()
    if st == 'ACCEPTED':
        return 'APPROVED', 'Đã tiếp nhận'
    if st == 'INVALID':
        return 'REJECTED', 'Từ chối'
    return 'PENDING', 'Chờ kiểm tra'


class RecruitmentSessionService:
    def __init__(self, conn: DBConnection):
        self.conn = conn

    async def publication(self, actor: User, identity: UUID):
        from modules.recruitment_sessions.dtos import JdResponse

        detail = await self.detail(actor, identity)
        deadline = detail.application_deadline
        if deadline and deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=UTC)
        if detail.status != 'OPEN' or (deadline and deadline <= datetime.now(UTC)):
            raise JdError(
                409, 'Phiên đã đóng hoặc hết hạn; không xuất bản đăng nhận CV mới.'
            )
        if not detail.application_email:
            raise JdError(
                409,
                'Phiên chưa có email nhận CV. Cần bổ sung cấu hình Gmail và cập nhật dữ liệu phiên cũ.',
            )
        async with self.conn.async_sessionmaker() as session:
            jd = await session.get(JobDescriptionModel, detail.jd_id)
            if jd is None or jd.status not in ('APPROVED', 'COMPLETED'):
                raise JdError(409, 'JD chưa sẵn sàng để đăng tuyển.')
            return JdResponse.model_validate(jd), detail

    async def _compute_counts(
        self, session, session_ids: list[UUID]
    ) -> dict[UUID, dict[str, int]]:
        if not session_ids:
            return {}
        from modules.cv.domain.enums import CvStatus
        from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
        from modules.email_cv.models import GmailCvImport
        from modules.offers.models import OfferModel

        rows = (
            await session.execute(
                select(
                    GmailCvImport.recruitment_session_id,
                    GmailCvImport.intake_status,
                    func.count().label('cnt'),
                )
                .where(GmailCvImport.recruitment_session_id.in_(session_ids))
                .group_by(
                    GmailCvImport.recruitment_session_id, GmailCvImport.intake_status
                )
            )
        ).all()

        result: dict[UUID, dict[str, int]] = {
            sid: {'hired': 0, 'pending': 0, 'total': 0} for sid in session_ids
        }
        for sid, st, cnt in rows:
            if sid not in result:
                continue
            count_val = int(cnt or 0)
            result[sid]['total'] += count_val
            st_upper = (st or '').upper()
            if st_upper not in ('ACCEPTED', 'INVALID'):
                result[sid]['pending'] += count_val

        hired_rows = (
            await session.execute(
                select(
                    CvModel.recruitment_session_id,
                    func.count(distinct(CvModel.id)).label('hired_cnt'),
                )
                .outerjoin(
                    OfferModel,
                    (OfferModel.cv_id == CvModel.id)
                    & (OfferModel.recruitment_session_id == CvModel.recruitment_session_id)
                    & (OfferModel.status == 'ACCEPTED'),
                )
                .where(
                    CvModel.recruitment_session_id.in_(session_ids),
                    CvModel.deleted_at.is_(None),
                    or_(
                        CvModel.status == CvStatus.HIRED,
                        OfferModel.id.isnot(None),
                    ),
                )
                .group_by(CvModel.recruitment_session_id)
            )
        ).all()
        for sid, hired_cnt in hired_rows:
            if sid in result:
                result[sid]['hired'] = int(hired_cnt or 0)

        return result

    async def _get_session(self, session, identity: UUID, lock: bool = False):
        query = select(RecruitmentSessionModel).where(
            RecruitmentSessionModel.id == identity
        )
        if lock and session.bind.dialect.name != 'sqlite':
            query = query.with_for_update()
        rec_session = (await session.execute(query)).scalar_one_or_none()
        if rec_session is None:
            raise JdError(404, 'Không tìm thấy phiên tuyển dụng.')
        return rec_session

    async def create(
        self, dto: CreateSessionRequest, *, actor_id: UUID | None = None
    ) -> SessionResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            # 1. Validate JD
            jd_query = select(JobDescriptionModel).where(
                JobDescriptionModel.id == dto.jd_id
            )
            if session.bind.dialect.name != 'sqlite':
                jd_query = jd_query.with_for_update()
            jd = (await session.execute(jd_query)).scalar_one_or_none()
            if jd is None:
                raise JdError(404, 'Không tìm thấy JD tương ứng.')
            if jd.status not in ('APPROVED', 'COMPLETED'):
                raise JdError(
                    409,
                    f'Chỉ được mở phiên tuyển dụng cho JD đã được duyệt hoặc hoàn thiện. Trạng thái JD hiện tại: {jd.status}.',
                )

            # Serialize creation per JD so concurrent API requests cannot open two sessions.
            has_open = (
                await session.execute(
                    select(
                        exists().where(
                            RecruitmentSessionModel.jd_id == dto.jd_id,
                            RecruitmentSessionModel.status == 'OPEN',
                        )
                    )
                )
            ).scalar_one()
            if has_open:
                raise JdError(
                    409,
                    'JD đã có phiên đang mở. Xem phiên hiện tại hoặc đóng phiên trước khi mở đợt mới.',
                )

            # 2. Validate HM
            hm_id = dto.hiring_manager_id or jd.created_by
            hm = await session.get(UserModel, hm_id)
            if hm is None or not hm.is_active:
                raise JdError(
                    400, 'Tài khoản Hiring Manager không hợp lệ hoặc đã bị khóa.'
                )
            role_val = getattr(hm.role, 'value', hm.role)
            if str(role_val).lower() != Role.HIRING_MANAGER.value:
                raise JdError(
                    400, 'Người phụ trách chuyên môn phải có vai trò HIRING_MANAGER.'
                )

            if not dto.assigned_hr_id:
                raise JdError(422, 'Chọn HR phụ trách trước khi mở phiên.')
            # 3. Validate HR
            hr = None
            if dto.assigned_hr_id:
                hr = await session.get(UserModel, dto.assigned_hr_id)
                if hr is None or not hr.is_active or hr.deleted_at is not None:
                    raise JdError(
                        400, 'Tài khoản HR được phân công không hợp lệ hoặc đã bị khóa.'
                    )
                hr_role_val = getattr(hr.role, 'value', hr.role)
                if str(hr_role_val).lower() != Role.HR.value:
                    raise JdError(
                        400, 'Người được phân công phụ trách phiên phải có vai trò HR.'
                    )

            from core.config import settings
            from modules.recruitment_sessions.application_email import build_application_email

            # Client may send intake_code (e.g. bound form fields); always ignore and generate.
            code = 'cv-' + uuid4().hex[:12]
            application_email = build_application_email(settings.gmail.mailbox, code)

            now = datetime.now(UTC)
            new_session = RecruitmentSessionModel(
                id=uuid4(),
                jd_id=dto.jd_id,
                hiring_manager_id=hm_id,
                assigned_hr_id=dto.assigned_hr_id,
                department_id=dto.department_id,
                intake_code=code,
                application_email=application_email,
                headcount=dto.headcount,
                salary_min=dto.salary_min,
                salary_max=dto.salary_max,
                currency=dto.currency,
                sla_due_at=dto.sla_due_at,
                application_deadline=dto.application_deadline,
                status='OPEN',
                created_at=now,
                updated_at=now,
            )
            session.add(new_session)
            await session.flush()
            await session.refresh(new_session)
            await notify_session(
                session,
                new_session,
                actor_id,
                'SESSION_ASSIGNED',
                'Bạn được phân công phiên tuyển dụng',
                recipients=(new_session.assigned_hr_id,),
            )
            await notify_session(
                session,
                new_session,
                actor_id,
                'SESSION_OPENED',
                'Phiên tuyển dụng mới được mở',
                recipients=(new_session.hiring_manager_id,),
            )

            return SessionResponse(
                id=new_session.id,
                jd_id=new_session.jd_id,
                jd_role=jd.role,
                jd_level=jd.level,
                jd_skills=jd.skills or [],
                hiring_manager_id=new_session.hiring_manager_id,
                hiring_manager_name=hm.fullname,
                assigned_hr_id=new_session.assigned_hr_id,
                assigned_hr_name=hr.fullname if hr else None,
                department_id=new_session.department_id,
                intake_code=new_session.intake_code,
                application_email=new_session.application_email,
                headcount=new_session.headcount,
                hired_count=0,
                pending_cv_count=0,
                total_cv_count=0,
                salary_min=new_session.salary_min,
                salary_max=new_session.salary_max,
                currency=new_session.currency,
                sla_due_at=new_session.sla_due_at,
                application_deadline=new_session.application_deadline,
                status=new_session.status,
                created_at=new_session.created_at,
                updated_at=new_session.updated_at,
            )

    async def listing(
        self,
        actor: User,
        page: int,
        page_size: int,
        status: str | None,
        jd_id: UUID | None,
        assigned_hr_id: UUID | None,
        intake_code: str | None,
        search: str,
    ) -> dict:
        conditions = []
        # Role-based visibility
        role_val = getattr(actor.role, 'value', actor.role)
        role_str = str(role_val).lower()
        if role_str == 'hr':
            # HR: chỉ thấy các session được phân công cho họ
            conditions.append(RecruitmentSessionModel.assigned_hr_id == actor.id)
        elif role_str == 'hiring_manager':
            # HM: thấy các session liên quan (họ phụ trách hoặc do họ tạo JD)
            conditions.append(
                or_(
                    RecruitmentSessionModel.hiring_manager_id == actor.id,
                    JobDescriptionModel.created_by == actor.id,
                )
            )
        # HR Manager (và Admin nếu có): hiện tất cả
        # Filters
        if status:
            conditions.append(RecruitmentSessionModel.status == status.upper())
        if jd_id:
            conditions.append(RecruitmentSessionModel.jd_id == jd_id)
        if assigned_hr_id:
            conditions.append(RecruitmentSessionModel.assigned_hr_id == assigned_hr_id)
        if intake_code:
            conditions.append(
                RecruitmentSessionModel.intake_code == intake_code.strip().lower()
            )
        if search:
            pattern = (
                '%'
                + search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
                + '%'
            )
            conditions.append(
                or_(
                    JobDescriptionModel.role.ilike(pattern, escape='!'),
                    RecruitmentSessionModel.intake_code.ilike(pattern, escape='!'),
                )
            )

        async with self.conn.async_sessionmaker() as session:
            count_query = (
                select(func.count())
                .select_from(RecruitmentSessionModel)
                .join(
                    JobDescriptionModel,
                    JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                )
                .where(*conditions)
            )
            total = (await session.execute(count_query)).scalar_one()

            # Aliases for HM and HR users
            hm_alias = UserModel
            from sqlalchemy.orm import aliased

            hr_user = aliased(UserModel)

            query = (
                select(
                    RecruitmentSessionModel,
                    JobDescriptionModel.role.label('jd_role'),
                    JobDescriptionModel.level.label('jd_level'),
                    JobDescriptionModel.skills.label('jd_skills'),
                    hm_alias.fullname.label('hm_name'),
                    hr_user.fullname.label('hr_name'),
                )
                .join(
                    JobDescriptionModel,
                    JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                )
                .join(
                    hm_alias, hm_alias.id == RecruitmentSessionModel.hiring_manager_id
                )
                .outerjoin(
                    hr_user, hr_user.id == RecruitmentSessionModel.assigned_hr_id
                )
                .where(*conditions)
                .order_by(
                    RecruitmentSessionModel.created_at.desc(),
                    RecruitmentSessionModel.id,
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            rows = (await session.execute(query)).all()
            counts_map = await self._compute_counts(session, [r[0].id for r in rows])

            items = [
                SessionResponse(
                    id=rec.id,
                    jd_id=rec.jd_id,
                    jd_role=jd_role,
                    jd_level=jd_level,
                    jd_skills=jd_skills or [],
                    hiring_manager_id=rec.hiring_manager_id,
                    hiring_manager_name=hm_name,
                    assigned_hr_id=rec.assigned_hr_id,
                    assigned_hr_name=hr_name,
                    department_id=rec.department_id,
                    intake_code=rec.intake_code,
                    application_email=rec.application_email,
                    headcount=rec.headcount,
                    hired_count=counts_map.get(rec.id, {}).get('hired', 0),
                    pending_cv_count=counts_map.get(rec.id, {}).get('pending', 0),
                    total_cv_count=counts_map.get(rec.id, {}).get('total', 0),
                    salary_min=rec.salary_min,
                    salary_max=rec.salary_max,
                    currency=rec.currency,
                    sla_due_at=rec.sla_due_at,
                    application_deadline=rec.application_deadline,
                    status=rec.status,
                    created_at=rec.created_at,
                    updated_at=rec.updated_at,
                )
                for rec, jd_role, jd_level, jd_skills, hm_name, hr_name in rows
            ]
            return dict(items=items, total=total, page=page, page_size=page_size)

    async def detail(self, actor: User, identity: UUID) -> SessionDetailResponse:
        from sqlalchemy.orm import aliased

        hr_user = aliased(UserModel)

        async with self.conn.async_sessionmaker() as session:
            query = (
                select(
                    RecruitmentSessionModel,
                    JobDescriptionModel,
                    UserModel,
                    hr_user,
                )
                .join(
                    JobDescriptionModel,
                    JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                )
                .join(
                    UserModel, UserModel.id == RecruitmentSessionModel.hiring_manager_id
                )
                .outerjoin(
                    hr_user, hr_user.id == RecruitmentSessionModel.assigned_hr_id
                )
                .where(RecruitmentSessionModel.id == identity)
            )
            row = (await session.execute(query)).first()
            if row is None:
                raise JdError(404, 'Không tìm thấy phiên tuyển dụng.')

            rec, jd, hm, hr = row

            role_val = getattr(actor.role, 'value', actor.role)
            role_str = str(role_val).lower()
            if role_str == 'hr' and rec.assigned_hr_id != actor.id:
                raise JdError(404, 'Không tìm thấy phiên tuyển dụng.')
            if (
                role_str == 'hiring_manager'
                and rec.hiring_manager_id != actor.id
                and jd.created_by != actor.id
            ):
                raise JdError(404, 'Không tìm thấy phiên tuyển dụng.')

            counts_map = await self._compute_counts(session, [rec.id])
            c_info = counts_map.get(rec.id, {})

            return SessionDetailResponse(
                id=rec.id,
                jd_id=rec.jd_id,
                jd_role=jd.role,
                jd_level=jd.level,
                jd_skills=jd.skills or [],
                hiring_manager_id=rec.hiring_manager_id,
                hiring_manager_name=hm.fullname if hm else None,
                assigned_hr_id=rec.assigned_hr_id,
                assigned_hr_name=hr.fullname if hr else None,
                department_id=rec.department_id,
                intake_code=rec.intake_code,
                application_email=rec.application_email,
                headcount=rec.headcount,
                hired_count=c_info.get('hired', 0),
                pending_cv_count=c_info.get('pending', 0),
                total_cv_count=c_info.get('total', 0),
                salary_min=rec.salary_min,
                salary_max=rec.salary_max,
                currency=rec.currency,
                sla_due_at=rec.sla_due_at,
                application_deadline=rec.application_deadline,
                status=rec.status,
                created_at=rec.created_at,
                updated_at=rec.updated_at,
                job_description=SessionJdSummary(
                    id=jd.id,
                    role=jd.role,
                    level=jd.level,
                    skills=jd.skills,
                    work_mode=jd.work_mode,
                    work_location=jd.work_location,
                    employment_type=jd.employment_type,
                    scoring_weights=jd.scoring_weights,
                    status=jd.status,
                ),
                hiring_manager=SessionUserSummary(
                    id=hm.id,
                    fullname=hm.fullname,
                    email=hm.email,
                )
                if hm
                else None,
                assigned_hr=SessionUserSummary(
                    id=hr.id,
                    fullname=hr.fullname,
                    email=hr.email,
                )
                if hr
                else None,
            )

    async def update(
        self,
        identity: UUID,
        dto: UpdateSessionRequest,
        *,
        actor_id: UUID | None = None,
        check_handoff: Callable[[AsyncSession], Awaitable[None]] | None = None,
    ) -> SessionResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            if check_handoff:
                await session.execute(text('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE'))
            rec = await self._get_session(session, identity, lock=True)
            if rec.status == 'CLOSED':
                raise JdError(409, 'Phiên tuyển dụng đã đóng, không thể chỉnh sửa.')

            # Validate HR if changed
            hr_user = None
            if dto.assigned_hr_id is not None:
                if check_handoff:
                    hr_user = await session.get(
                        UserModel, dto.assigned_hr_id, with_for_update=True
                    )
                else:
                    hr_user = await session.get(UserModel, dto.assigned_hr_id)
                if hr_user is None or not hr_user.is_active or (check_handoff and hr_user.deleted_at is not None):
                    raise JdError(
                        400, 'Tài khoản HR được phân công không hợp lệ hoặc đã bị khóa.'
                    )
                hr_role_val = getattr(hr_user.role, 'value', hr_user.role)
                if str(hr_role_val).lower() != Role.HR.value:
                    raise JdError(
                        400, 'Người được phân công phụ trách phiên phải có vai trò HR.'
                    )

            if (
                'intake_code' in dto.model_fields_set
                and dto.intake_code != rec.intake_code
            ):
                raise JdError(
                    409, 'Không được đổi mã phiên hoặc địa chỉ đã dùng đăng tuyển.'
                )

            if check_handoff:
                await check_handoff(session)

            # Apply fields
            previous_hr = rec.assigned_hr_id
            for key, value in dto.model_dump(exclude_unset=True).items():
                setattr(rec, key, value)
            rec.updated_at = datetime.now(UTC)

            await session.flush()
            await session.refresh(rec)

            if rec.assigned_hr_id != previous_hr:
                await notify_session(
                    session,
                    rec,
                    actor_id,
                    'SESSION_ASSIGNED',
                    'Bạn được phân công phiên tuyển dụng',
                    recipients=(rec.assigned_hr_id,),
                )
                await notify_session(
                    session,
                    rec,
                    actor_id,
                    'SESSION_UNASSIGNED',
                    'Phân công phiên tuyển dụng đã thay đổi',
                    recipients=(previous_hr, rec.hiring_manager_id),
                )

            jd = await session.get(JobDescriptionModel, rec.jd_id)
            hm = await session.get(UserModel, rec.hiring_manager_id)
            hr = (
                await session.get(UserModel, rec.assigned_hr_id)
                if rec.assigned_hr_id
                else None
            )
            counts_map = await self._compute_counts(session, [rec.id])
            c_info = counts_map.get(rec.id, {})

            return SessionResponse(
                id=rec.id,
                jd_id=rec.jd_id,
                jd_role=jd.role if jd else None,
                jd_level=jd.level if jd else None,
                jd_skills=(jd.skills or []) if jd else [],
                hiring_manager_id=rec.hiring_manager_id,
                hiring_manager_name=hm.fullname if hm else None,
                assigned_hr_id=rec.assigned_hr_id,
                assigned_hr_name=hr.fullname if hr else None,
                department_id=rec.department_id,
                intake_code=rec.intake_code,
                application_email=rec.application_email,
                headcount=rec.headcount,
                hired_count=c_info.get('hired', 0),
                pending_cv_count=c_info.get('pending', 0),
                total_cv_count=c_info.get('total', 0),
                salary_min=rec.salary_min,
                salary_max=rec.salary_max,
                currency=rec.currency,
                sla_due_at=rec.sla_due_at,
                application_deadline=rec.application_deadline,
                status=rec.status,
                created_at=rec.created_at,
                updated_at=rec.updated_at,
            )

    async def close(
        self, identity: UUID, *, actor_id: UUID | None = None
    ) -> SessionResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            rec = await self._get_session(session, identity, lock=True)
            if rec.status != 'CLOSED':
                rec.status = 'CLOSED'
                await notify_session(
                    session, rec, actor_id, 'SESSION_CLOSED', 'Phiên tuyển dụng đã đóng'
                )
                rec.updated_at = datetime.now(UTC)
                await session.flush()
                await session.refresh(rec)

            jd = await session.get(JobDescriptionModel, rec.jd_id)
            hm = await session.get(UserModel, rec.hiring_manager_id)
            hr = (
                await session.get(UserModel, rec.assigned_hr_id)
                if rec.assigned_hr_id
                else None
            )
            counts_map = await self._compute_counts(session, [rec.id])
            c_info = counts_map.get(rec.id, {})

            return SessionResponse(
                id=rec.id,
                jd_id=rec.jd_id,
                jd_role=jd.role if jd else None,
                jd_level=jd.level if jd else None,
                jd_skills=(jd.skills or []) if jd else [],
                hiring_manager_id=rec.hiring_manager_id,
                hiring_manager_name=hm.fullname if hm else None,
                assigned_hr_id=rec.assigned_hr_id,
                assigned_hr_name=hr.fullname if hr else None,
                department_id=rec.department_id,
                intake_code=rec.intake_code,
                application_email=rec.application_email,
                headcount=rec.headcount,
                hired_count=c_info.get('hired', 0),
                pending_cv_count=c_info.get('pending', 0),
                total_cv_count=c_info.get('total', 0),
                salary_min=rec.salary_min,
                salary_max=rec.salary_max,
                currency=rec.currency,
                sla_due_at=rec.sla_due_at,
                application_deadline=rec.application_deadline,
                status=rec.status,
                created_at=rec.created_at,
                updated_at=rec.updated_at,
            )

    async def form_options(self, actor: User) -> dict:
        async with self.conn.async_sessionmaker() as session:
            jd_rows = (
                (
                    await session.execute(
                        select(JobDescriptionModel)
                        .where(
                            JobDescriptionModel.status.in_(('APPROVED', 'COMPLETED'))
                        )
                        .order_by(JobDescriptionModel.updated_at.desc())
                    )
                )
                .scalars()
                .all()
            )

            hr_rows = (
                (
                    await session.execute(
                        select(UserModel)
                        .where(UserModel.is_active == True)  # noqa: E712
                        .order_by(UserModel.fullname)
                    )
                )
                .scalars()
                .all()
            )

            hrs = [
                {
                    'id': str(u.id),
                    'fullname': u.fullname or u.email,
                    'email': u.email,
                }
                for u in hr_rows
                if str(getattr(u.role, 'value', u.role)).lower() == 'hr'
            ]
            interviewers = [
                {
                    'id': str(u.id),
                    'fullname': u.fullname or u.email,
                    'email': u.email,
                }
                for u in hr_rows
                if str(getattr(u.role, 'value', u.role)).lower()
                in ('technical_interviewer', 'interviewer')
            ]
            jds = [
                {
                    'id': str(j.id),
                    'role': j.role,
                    'level': j.level,
                    'skills': j.skills or [],
                    'status': j.status,
                }
                for j in jd_rows
            ]
            return {'jds': jds, 'hrs': hrs, 'interviewers': interviewers}

    async def list_session_cvs(
        self,
        actor: User,
        identity: UUID,
        status: str | None = None,
        search: str = '',
    ) -> dict:
        from modules.cv.infrastructure.persistence.models.tables.candidate import (
            CandidateModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
        from modules.cv.infrastructure.persistence.models.tables.education import (
            EducationModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.skill import (
            CvSkillModel,
            SkillModel,
        )
        from modules.email_cv.models import GmailCvImport

        # Verify session exists & actor has permission
        await self.detail(actor, identity)

        async with self.conn.async_sessionmaker() as session:
            rows = (
                await session.execute(
                    select(GmailCvImport, CvModel, CandidateModel)
                    .join(CvModel, CvModel.id == GmailCvImport.cv_id)
                    .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                    .where(
                        GmailCvImport.recruitment_session_id == identity,
                        GmailCvImport.intake_status.in_(
                            ('PENDING_REVIEW', 'ACCEPTED', 'INVALID')
                        ),
                    )
                    .order_by(GmailCvImport.imported_at.desc(), GmailCvImport.id)
                )
            ).all()

            if not rows:
                return {'items': [], 'total': 0}

            cv_ids = [r[1].id for r in rows]

            skill_rows = (
                await session.execute(
                    select(CvSkillModel.cv_id, SkillModel.name)
                    .join(SkillModel, SkillModel.id == CvSkillModel.skill_id)
                    .where(CvSkillModel.cv_id.in_(cv_ids))
                )
            ).all()
            skills_by_cv: dict[UUID, list[str]] = {}
            for cid, sname in skill_rows:
                skills_by_cv.setdefault(cid, []).append(sname)

            edu_rows = (
                (
                    await session.execute(
                        select(EducationModel).where(EducationModel.cv_id.in_(cv_ids))
                    )
                )
                .scalars()
                .all()
            )
            edu_by_cv: dict[UUID, str] = {}
            for edu in edu_rows:
                if edu.cv_id not in edu_by_cv:
                    parts = [
                        p
                        for p in (edu.institution, edu.degree, edu.field_of_study)
                        if p
                    ]
                    if parts:
                        edu_by_cv[edu.cv_id] = ' - '.join(parts)

            items: list[SessionCvItemResponse] = []
            search_q = search.strip().lower()
            status_filter = (
                status.strip().upper() if status and status.upper() != 'ALL' else None
            )

            for imp, cv, cand in rows:
                mapped_status, mapped_label = _map_intake_status(imp.intake_status)
                if status_filter and mapped_status != status_filter:
                    continue

                cv_skills = skills_by_cv.get(cv.id, [])
                full_name = cand.full_name or imp.sender or 'Ứng viên'
                email = cand.email or imp.sender
                phone = cand.phone_number or '--'

                if search_q:
                    match_name = search_q in full_name.lower()
                    match_email = bool(email and search_q in email.lower())
                    match_skill = any(search_q in sk.lower() for sk in cv_skills)
                    if not (match_name or match_email or match_skill):
                        continue

                items.append(
                    SessionCvItemResponse(
                        id=imp.id,
                        cv_file_id=imp.cv_file_id,
                        processing_status=cv.processing_status.value,
                        cv_id=cv.id,
                        full_name=full_name,
                        email=email,
                        phone=phone,
                        title=cv.title,
                        total_months_of_experience=cv.total_months_of_experience,
                        experience_label=_format_experience(
                            cv.total_months_of_experience
                        ),
                        skills=cv_skills,
                        education=edu_by_cv.get(cv.id, 'Chưa có dữ liệu học vấn'),
                        summary=cv.summary or 'Chưa có dữ liệu trích xuất.',
                        file_name=imp.filename
                        or f'CV_{full_name.replace(" ", "_")}.pdf',
                        status=mapped_status,  # type: ignore[arg-type]
                        status_label=mapped_label,
                        screening_result=imp.screening_result,
                        screening_note=imp.screening_note,
                        screened_by=imp.screened_by,
                        screened_at=imp.screened_at,
                        imported_at=imp.imported_at,
                        interview_schedule=cv.interview_schedule,
                        cv_status=cv.status.value,
                        final_score=float(cv.final_score) if cv.final_score is not None else None,
                    )
                )

            return {'items': items, 'total': len(items)}

    async def decide_session_cv(
        self,
        actor: User,
        identity: UUID,
        import_id: str,
        action: str,
        reason: str = '',
    ) -> dict:
        from modules.email_cv.models import GmailCvImport, GmailIntakeEvent

        # Check access to this session
        await self.detail(actor, identity)

        async with self.conn.async_sessionmaker() as session, session.begin():
            recruitment = await self._get_session(session, identity, lock=True)
            if actor.role != Role.HR or recruitment.assigned_hr_id != actor.id:
                raise JdError(
                    403,
                    'Chỉ HR được phân công cho phiên mới được tiếp nhận hoặc từ chối CV.',
                )
            if recruitment.status != 'OPEN':
                raise JdError(409, 'Phiên đã đóng, không thể xử lý thêm CV.')
            imp = (
                await session.execute(
                    select(GmailCvImport)
                    .where(
                        GmailCvImport.id == import_id,
                        GmailCvImport.recruitment_session_id == identity,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if imp is None:
                raise JdError(404, 'Không tìm thấy hồ sơ ứng tuyển trong phiên này.')

            act = action.strip().lower()
            if act not in ('approve', 'reject'):
                raise JdError(422, 'Thao tác không hợp lệ.')
            target = 'ACCEPTED' if act == 'approve' else 'INVALID'
            if (
                imp.intake_status in ('ACCEPTED', 'INVALID')
                and imp.intake_status != target
            ):
                raise JdError(409, 'CV đã xử lý; không thể đổi quyết định tiếp nhận.')
            if imp.intake_status not in ('PENDING_REVIEW', target):
                raise JdError(
                    409, 'CV chưa được điều phối tới HR. HR Manager cần xử lý trước.'
                )
            unchanged = imp.intake_status == target
            if act == 'approve':
                imp.intake_status = 'ACCEPTED'
                event_action = 'accept'
                default_reason = 'Duyệt hồ sơ ứng viên trong phiên tuyển dụng'
            else:
                imp.intake_status = 'INVALID'
                event_action = 'reject'
                default_reason = 'Từ chối hồ sơ ứng viên trong phiên tuyển dụng'

            if not unchanged:
                session.add(
                    GmailIntakeEvent(
                        id=uuid4(),
                        import_id=imp.id,
                        actor_id=actor.id,
                        action=event_action,
                        reason=reason.strip() or default_reason,
                        session_id=identity,
                        created_at=datetime.now(UTC),
                    )
                )
            await session.flush()

            counts_map = await self._compute_counts(session, [identity])
            c_info = counts_map.get(identity, {'hired': 0, 'pending': 0, 'total': 0})
            mapped_status, mapped_label = _map_intake_status(imp.intake_status)

            return {
                'id': imp.id,
                'cv_id': str(imp.cv_id),
                'status': mapped_status,
                'status_label': mapped_label,
                'hired_count': c_info['hired'],
                'pending_cv_count': c_info['pending'],
                'total_cv_count': c_info['total'],
            }

    async def delete(self, identity: UUID) -> None:
        from modules.email_cv.models import GmailCvImport, GmailIntakeEvent

        try:
            async with self.conn.async_sessionmaker() as session, session.begin():
                rec = await self._get_session(session, identity, lock=True)
                # Check references in GmailCvImport and GmailIntakeEvent
                for model, col in (
                    (GmailCvImport, GmailCvImport.recruitment_session_id),
                    (GmailIntakeEvent, GmailIntakeEvent.session_id),
                ):
                    has_ref = (
                        await session.execute(select(exists().where(col == identity)))
                    ).scalar_one()
                    if has_ref:
                        raise JdError(
                            409,
                            'Phiên tuyển dụng đã có CV tiếp nhận hoặc sự kiện liên quan, không thể xóa.',
                        )
                await session.delete(rec)
                await session.flush()
        except IntegrityError:
            raise JdError(
                409, 'Phiên tuyển dụng có dữ liệu liên quan, không thể xóa.'
            ) from None
