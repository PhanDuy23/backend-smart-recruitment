"""Compose invitations from existing data without changing screening decisions."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from modules.company.models import CompanyProfileModel
from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.email_cv.candidate_email_dtos import SendCvPassedEmail
from modules.email_cv.candidate_email_service import (
    EMAIL,
    CandidateEmailService,
    email_data,
)
from modules.email_cv.models import CandidateEmail
from modules.email_cv.template_dtos import render_template
from modules.email_cv.template_model import EmailTemplateModel
from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.recruitment_sessions.service import JdError
from modules.users.domain.entities import User
from modules.users.domain.enums import Role


def require_sending_hr(actor: User, rec: RecruitmentSessionModel) -> None:
    if actor.role != Role.HR or rec.assigned_hr_id != actor.id:
        raise JdError(403, 'Chỉ HR phụ trách phiên được soạn và gửi thư.')
    if rec.status != 'OPEN':
        raise JdError(409, 'Phiên tuyển dụng đã đóng.')


async def invitation_context(
    db: AsyncSession,
    actor: User,
    cv_id: UUID,
    write: bool = False,
    sending: bool = True,
) -> tuple[CvModel, RecruitmentSessionModel, CandidateModel]:
    cv = await db.get(CvModel, cv_id)
    if cv is None or cv.deleted_at is not None:
        raise JdError(404, 'Không tìm thấy CV.')
    query = select(RecruitmentSessionModel).where(
        RecruitmentSessionModel.id == cv.recruitment_session_id
    )
    if write:
        query = query.with_for_update()
    rec = (await db.execute(query)).scalar_one_or_none()
    if rec is None or actor.role not in (Role.HR, Role.HR_MANAGER):
        raise JdError(404, 'Không tìm thấy phiên được phép xem.')
    if actor.role == Role.HR and rec.assigned_hr_id != actor.id:
        raise JdError(404, 'Không tìm thấy CV được phân công.')
    person = await db.get(CandidateModel, cv.candidate_id)
    if person is None or person.deleted_at is not None:
        raise JdError(404, 'Ứng viên không còn tồn tại.')
    if write:
        if actor.role != Role.HR:
            raise JdError(403, 'Chỉ HR phụ trách phiên được xử lý thư.')
        if sending:
            require_sending_hr(actor, rec)
        cv = (
            await db.execute(
                select(CvModel)
                .where(CvModel.id == cv_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        validate_current_cv(cv, rec, sending)
    return cv, rec, person


def validate_current_cv(
    cv: CvModel, rec: RecruitmentSessionModel, sending: bool
) -> None:
    if (cv.deleted_at, cv.recruitment_session_id) != (None, rec.id):
        raise JdError(409, 'CV đã thay đổi, cần kiểm tra lại.')
    if sending and cv.status not in (CvStatus.CV_PASSED, CvStatus.INTERVIEW_PASSED):
        raise JdError(409, 'CV phải đạt vòng hồ sơ trước khi gửi thư mời.')


class InterviewInvitationService:
    def __init__(self, mail: CandidateEmailService) -> None:
        self.conn, self.oauth = mail.conn, mail.oauth

    async def preview(
        self, actor: User, cv_id: UUID, template_id: UUID | None = None
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db:
            cv, rec, person = await invitation_context(db, actor, cv_id, write=True)
            jd = await db.get(JobDescriptionModel, rec.jd_id)
            company = (
                await db.execute(
                    select(CompanyProfileModel)
                    .order_by(CompanyProfileModel.created_at, CompanyProfileModel.id)
                    .limit(1)
                )
            ).scalar_one_or_none()
            if company is None:
                raise JdError(409, 'Chưa cấu hình thông tin công ty.')
            try:
                recipient = EMAIL.validate_python(person.email)
            except ValidationError:
                recipient = None
            raw_mode = (getattr(cv, 'interview_mode', None) or '').strip().upper()
            mode_label = (
                'Trực tuyến qua Google Meet'
                if raw_mode == 'ONLINE'
                else (
                    'Phỏng vấn trực tiếp tại văn phòng'
                    if raw_mode == 'OFFLINE'
                    else (getattr(cv, 'interview_mode', None) or None)
                )
            )
            variables = {
                'candidate_name': person.full_name,
                'candidate_email': person.email,
                'candidate_phone': person.phone_number,
                'position': jd.role if jd else cv.title,
                'interview_schedule': cv.interview_schedule,
                'hr_name': actor.fullname,
                'hr_email': actor.email,
                'hr_phone': getattr(actor, 'phone_number', None),
                'company_name': company.name,
                'company_address': company.address,
                'company_phone': company.phone,
                'company_email': company.email,
                'company_website': company.website,
                'company_signature': company.email_signature,
                'interview_mode': mode_label,
                'interview_location': getattr(cv, 'interview_location', None),
            }
            query = select(EmailTemplateModel).where(
                EmailTemplateModel.kind == 'INTERVIEW_INVITATION',
                EmailTemplateModel.is_active.is_(True),
            )
            query = (
                query.where(EmailTemplateModel.id == template_id)
                if template_id
                else query.where(EmailTemplateModel.is_default.is_(True))
            )
            template = (await db.execute(query)).scalar_one_or_none()
            if template is None:
                raise JdError(
                    409,
                    'Không có mẫu thư mời đang hoạt động; HR Manager cần cấu hình mẫu.',
                )
            subject = render_template(template.subject, variables)
            body = render_template(template.body, variables)
            mailbox = self.oauth.config.mailbox.strip().lower()
            return {
                'cv_id': cv.id,
                'session_id': rec.id,
                'recipient': recipient,
                'template_id': template.id,
                'template_name': template.name,
                'subject': subject,
                'body': body,
                'variables': variables,
                'from_email': mailbox,
                'reply_to': mailbox,
                'content_type': 'text/plain',
                'warning': 'HR kiểm tra người nhận và thay các biến {{...}} bằng thông tin đã chốt trước khi gửi.',
            }

    async def enqueue(
        self, actor: User, cv_id: UUID, dto: SendCvPassedEmail
    ) -> dict[str, object]:
        self.oauth.configured()
        if '{{' in dto.body or '{{' in dto.subject:
            raise JdError(422, 'Cần điền đầy đủ các biến mẫu trước khi gửi.')
        try:
            async with self.conn.async_sessionmaker() as db, db.begin():
                cv, rec, _ = await invitation_context(db, actor, cv_id, write=True)
                rows = (
                    (
                        await db.execute(
                            select(CandidateEmail).where(
                                or_(
                                    CandidateEmail.idempotency_key
                                    == dto.idempotency_key,
                                    (CandidateEmail.cv_id == cv_id)
                                    & (CandidateEmail.kind == 'INTERVIEW_INVITATION')
                                    & (CandidateEmail.status != 'CANCELLED'),
                                )
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if rows:
                    row = rows[0]
                    if (
                        row.cv_id == cv_id
                        and row.idempotency_key == dto.idempotency_key
                        and (row.recipient, row.subject, row.body)
                        == (str(dto.recipient), dto.subject, dto.body)
                    ):
                        return email_data(row)
                    raise JdError(
                        409,
                        'Đã có thư mời hoặc khóa gửi đã dùng. Kiểm tra lịch sử trước khi gửi lại.',
                    )
                identity, now = uuid4(), datetime.now(UTC)
                mailbox = self.oauth.config.mailbox.strip().lower()
                row = CandidateEmail(
                    id=identity,
                    cv_id=cv.id,
                    import_id=None,
                    session_id=rec.id,
                    kind='INTERVIEW_INVITATION',
                    idempotency_key=dto.idempotency_key,
                    mailbox=mailbox,
                    recipient=str(dto.recipient),
                    subject=dto.subject,
                    body=dto.body,
                    requested_by=actor.id,
                    status='QUEUED',
                    attempts=0,
                    rfc_message_id=f'<candidate-{identity.hex}@{mailbox.split("@")[-1]}>',
                    created_at=now,
                    updated_at=now,
                )
                db.add(row)
                await db.flush()
                return email_data(row)
        except IntegrityError:
            raise JdError(409, 'Yêu cầu gửi trùng. Kiểm tra lịch sử.') from None

    async def history(
        self,
        actor: User,
        cv_id: UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db:
            await invitation_context(db, actor, cv_id)
            predicate = CandidateEmail.cv_id == cv_id
            if status:
                predicate = predicate & (CandidateEmail.status == status)
            total = (
                await db.execute(
                    select(func.count()).select_from(CandidateEmail).where(predicate)
                )
            ).scalar_one()
            rows = (
                (
                    await db.execute(
                        select(CandidateEmail)
                        .where(predicate)
                        .order_by(CandidateEmail.created_at.desc(), CandidateEmail.id)
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )
            return {
                'items': [email_data(row) for row in rows],
                'total': total,
                'page': page,
                'page_size': page_size,
            }

    async def retry(
        self, actor: User, cv_id: UUID, email_id: UUID
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db, db.begin():
            await invitation_context(db, actor, cv_id, write=True)
            row = (
                await db.execute(
                    select(CandidateEmail)
                    .where(
                        CandidateEmail.id == email_id,
                        CandidateEmail.cv_id == cv_id,
                        CandidateEmail.kind == 'INTERVIEW_INVITATION',
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise JdError(404, 'Không tìm thấy thư mời.')
            if row.status == 'QUEUED':
                return email_data(row)
            if row.status != 'FAILED':
                raise JdError(
                    409, 'Chỉ gửi lại thư FAILED; không gửi lại SENT/UNKNOWN.'
                )
            row.status, row.last_error = 'QUEUED', None
            row.revision += 1
            row.requested_by, row.updated_at = actor.id, datetime.now(UTC)
            return email_data(row)
