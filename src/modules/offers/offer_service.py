"""Offer management: thiết lập, cập nhật và chuyển trạng thái offer cho CV."""

from datetime import UTC, datetime
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.offers.models import OfferModel
from modules.offers.offer_dtos import (
    CandidateBrief,
    OfferCreateRequest,
    OfferMetricsResponse,
    OfferResponse,
    OfferStatusUpdateRequest,
    OfferUpdateRequest,
)
from modules.recruitment_sessions.models import RecruitmentSessionModel
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from shared.domain.exceptions import ConflictError, NotFoundError, UnprocessableError

_TERMINAL_STATUSES = ('ACCEPTED', 'REJECTED', 'CANCELLED')
_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    'PENDING_OFFER': {'OFFER_SET', 'CANCELLED'},
    'OFFER_SET': {'OFFER_SENT', 'CANCELLED'},
    'OFFER_SENT': {'ACCEPTED', 'REJECTED', 'CANCELLED'},
}


def _offer_response(offer: OfferModel, candidate: CandidateModel | None) -> OfferResponse:
    return OfferResponse.model_validate(
        {
            'id': offer.id,
            'cv_id': offer.cv_id,
            'candidate_id': offer.candidate_id,
            'recruitment_session_id': offer.recruitment_session_id,
            'status': offer.status,
            'salary_amount': offer.salary_amount,
            'salary_numeric': offer.salary_numeric,
            'salary_currency': offer.salary_currency,
            'start_date': offer.start_date,
            'deadline': offer.deadline,
            'work_location': offer.work_location,
            'contract_type': offer.contract_type,
            'probation_period': offer.probation_period,
            'note': offer.note,
            'rejection_reason': offer.rejection_reason,
            'created_at': offer.created_at,
            'updated_at': offer.updated_at,
            'candidate': (
                CandidateBrief(
                    id=candidate.id,
                    full_name=candidate.full_name,
                    email=candidate.email,
                    phone_number=candidate.phone_number,
                )
                if candidate is not None
                else None
            ),
        }
    )


def _search_clause(search: str | None):  # noqa: ANN202
    if not search:
        return None
    pattern = f'%{search}%'
    return or_(
        CandidateModel.full_name.ilike(pattern),
        CandidateModel.email.ilike(pattern),
        CandidateModel.phone_number.ilike(pattern),
    )


def _now() -> datetime:
    """Return current UTC time as naive datetime (matches legacy TIMESTAMP columns)."""
    return datetime.now(UTC).replace(tzinfo=None)


class OfferService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    # ── Truy cập phiên tuyển dụng theo vai trò ──────────────────────────────

    async def _load_session(
        self, db, session_id: UUID, actor: User  # noqa: ANN001
    ) -> RecruitmentSessionModel:
        session = await db.get(RecruitmentSessionModel, session_id)
        if session is None:
            msg = 'Không tìm thấy phiên tuyển dụng.'
            raise NotFoundError(msg)
        if actor.role == Role.HR and session.assigned_hr_id != actor.id:
            msg = 'Không tìm thấy phiên tuyển dụng được phân công.'
            raise NotFoundError(msg)
        if (
            actor.role == Role.HIRING_MANAGER
            and session.hiring_manager_id != actor.id
        ):
            msg = 'Không tìm thấy phiên tuyển dụng liên quan.'
            raise NotFoundError(msg)
        return session

    async def _require_offer_writer(self, actor: User) -> None:
        if actor.role not in (Role.HR, Role.HR_MANAGER):
            msg = 'Chỉ HR hoặc HR Manager được thao tác trên offer.'
            raise UnprocessableError(msg)

    async def _load_offer(self, db, offer_id: UUID, actor: User) -> OfferModel:  # noqa: ANN001
        offer = (
            (
                await db.execute(
                    select(OfferModel)
                    .join(
                        RecruitmentSessionModel,
                        RecruitmentSessionModel.id == OfferModel.recruitment_session_id,
                    )
                    .where(OfferModel.id == offer_id)
                    .execution_options(populate_existing=True)
                )
            )
            .scalar_one_or_none()
        )
        if offer is None:
            msg = 'Không tìm thấy offer.'
            raise NotFoundError(msg)
        await self._load_session(db, offer.recruitment_session_id, actor)
        return offer

    # ── Đọc ──────────────────────────────────────────────────────────────────

    async def list(
        self,
        actor: User,
        session_id: UUID,
        status: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[OfferResponse], int]:
        async with self.conn.async_sessionmaker() as db:
            session = await self._load_session(db, session_id, actor)
            filters = [OfferModel.recruitment_session_id == session.id]
            if status:
                filters.append(OfferModel.status == status)
            search_clause = _search_clause(search)
            if search_clause is not None:
                filters.append(search_clause)

            count = (
                await db.execute(
                    select(func.count())
                    .select_from(OfferModel)
                    .join(CandidateModel, CandidateModel.id == OfferModel.candidate_id)
                    .where(*filters)
                )
            ).scalar_one()

            rows = (
                (
                    await db.execute(
                        select(OfferModel, CandidateModel)
                        .join(CandidateModel, CandidateModel.id == OfferModel.candidate_id)
                        .where(*filters)
                        .order_by(OfferModel.created_at.desc())
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .unique()
                .all()
            )
            items = [_offer_response(offer, candidate) for offer, candidate in rows]
            return items, int(count)

    async def metrics(self, actor: User, session_id: UUID) -> OfferMetricsResponse:
        async with self.conn.async_sessionmaker() as db:
            session = await self._load_session(db, session_id, actor)
            rows = (
                (
                    await db.execute(
                        select(OfferModel.status, func.count())
                        .where(OfferModel.recruitment_session_id == session.id)
                        .group_by(OfferModel.status)
                    )
                )
                .all()
            )
            counts = {s: int(t) for s, t in rows}
            return OfferMetricsResponse(
                session_id=session.id,
                total=sum(counts.values()),
                pending=counts.get('PENDING_OFFER', 0),
                set=counts.get('OFFER_SET', 0),
                sent=counts.get('OFFER_SENT', 0),
                accepted=counts.get('ACCEPTED', 0),
                rejected=counts.get('REJECTED', 0),
                cancelled=counts.get('CANCELLED', 0),
            )

    async def get(self, actor: User, offer_id: UUID) -> OfferResponse:
        async with self.conn.async_sessionmaker() as db:
            offer = await self._load_offer(db, offer_id, actor)
            candidate = await db.get(CandidateModel, offer.candidate_id)
            return _offer_response(offer, candidate)

    async def get_by_cv(self, actor: User, cv_id: UUID) -> OfferResponse:
        async with self.conn.async_sessionmaker() as db:
            offer = (
                (
                    await db.execute(
                        select(OfferModel).where(OfferModel.cv_id == cv_id)
                    )
                )
                .scalar_one_or_none()
            )
            if offer is None:
                msg = 'CV này chưa có offer.'
                raise NotFoundError(msg)
            await self._load_session(db, offer.recruitment_session_id, actor)
            candidate = await db.get(CandidateModel, offer.candidate_id)
            return _offer_response(offer, candidate)

    # ── Ghi ──────────────────────────────────────────────────────────────────

    async def create(self, actor: User, dto: OfferCreateRequest) -> OfferResponse:
        await self._require_offer_writer(actor)
        async with self.conn.async_sessionmaker() as db, db.begin():
            cv = (
                (
                    await db.execute(
                        select(CvModel)
                        .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                        .where(
                            CvModel.id == dto.cv_id,
                            CvModel.deleted_at.is_(None),
                            CandidateModel.deleted_at.is_(None),
                        )
                    )
                )
                .unique()
                .scalar_one_or_none()
            )
            if cv is None:
                msg = 'CV không tồn tại hoặc đã bị xóa.'
                raise NotFoundError(msg)

            session = await self._load_session(db, cv.recruitment_session_id, actor)
            if session.status != 'OPEN':
                msg = 'Phiên tuyển dụng đã đóng, không thể thiết lập offer mới.'
                raise ConflictError(msg)

            existing = (
                await db.execute(
                    select(OfferModel.id).where(OfferModel.cv_id == dto.cv_id)
                )
            ).scalar_one_or_none()
            if existing is not None:
                msg = 'CV này đã có offer.'
                raise ConflictError(msg)

            offer = OfferModel(
                cv_id=cv.id,
                candidate_id=cv.candidate_id,
                recruitment_session_id=cv.recruitment_session_id,
                status='OFFER_SET',
                salary_amount=dto.salary_amount,
                salary_numeric=dto.salary_numeric,
                salary_currency=dto.salary_currency or 'VND',
                start_date=dto.start_date,
                deadline=dto.deadline,
                work_location=dto.work_location,
                contract_type=dto.contract_type,
                probation_period=dto.probation_period,
                note=dto.note,
            )
            db.add(offer)
            try:
                await db.flush()
            except IntegrityError as error:
                msg = 'CV này đã có offer.'
                raise ConflictError(msg) from error

            candidate = await db.get(CandidateModel, offer.candidate_id)
            return _offer_response(offer, candidate)

    async def update(
        self, actor: User, offer_id: UUID, dto: OfferUpdateRequest
    ) -> OfferResponse:
        await self._require_offer_writer(actor)
        async with self.conn.async_sessionmaker() as db, db.begin():
            offer = (
                (
                    await db.execute(
                        select(OfferModel)
                        .where(OfferModel.id == offer_id)
                        .with_for_update()
                        .execution_options(populate_existing=True)
                    )
                )
                .scalar_one_or_none()
            )
            if offer is None:
                msg = 'Không tìm thấy offer.'
                raise NotFoundError(msg)
            session = await self._load_session(db, offer.recruitment_session_id, actor)
            if session.status != 'OPEN':
                msg = 'Phiên tuyển dụng đã đóng, không thể cập nhật offer.'
                raise ConflictError(msg)
            if offer.status in _TERMINAL_STATUSES:
                msg = 'Offer đã kết thúc, không thể cập nhật thông tin.'
                raise ConflictError(msg)

            offer.salary_amount = dto.salary_amount
            offer.salary_numeric = dto.salary_numeric
            offer.salary_currency = dto.salary_currency or 'VND'
            offer.start_date = dto.start_date
            offer.deadline = dto.deadline
            offer.work_location = dto.work_location
            offer.contract_type = dto.contract_type
            offer.probation_period = dto.probation_period
            offer.note = dto.note
            if offer.status == 'PENDING_OFFER':
                offer.status = 'OFFER_SET'
            offer.updated_at = _now()

            candidate = await db.get(CandidateModel, offer.candidate_id)
            return _offer_response(offer, candidate)

    async def update_status(
        self, actor: User, offer_id: UUID, dto: OfferStatusUpdateRequest
    ) -> OfferResponse:
        await self._require_offer_writer(actor)
        async with self.conn.async_sessionmaker() as db, db.begin():
            offer = (
                (
                    await db.execute(
                        select(OfferModel)
                        .where(OfferModel.id == offer_id)
                        .with_for_update()
                        .execution_options(populate_existing=True)
                    )
                )
                .scalar_one_or_none()
            )
            if offer is None:
                msg = 'Không tìm thấy offer.'
                raise NotFoundError(msg)
            session = await self._load_session(db, offer.recruitment_session_id, actor)
            if session.status != 'OPEN':
                msg = 'Phiên tuyển dụng đã đóng, không thể thay đổi trạng thái offer.'
                raise ConflictError(msg)

            allowed = _ALLOWED_TRANSITIONS.get(offer.status, set())
            if dto.status not in allowed:
                msg = f'Không thể chuyển trạng thái từ {offer.status} sang {dto.status}.'
                raise ConflictError(msg)

            if dto.status == 'REJECTED' and not (dto.rejection_reason or '').strip():
                msg = 'Cần nhập lý do từ chối khi chuyển offer sang REJECTED.'
                raise UnprocessableError(msg)

            offer.status = dto.status
            offer.rejection_reason = (
                dto.rejection_reason if dto.status == 'REJECTED' else None
            )
            offer.updated_at = _now()

            if dto.status == 'ACCEPTED':
                cv = (
                    (
                        await db.execute(
                            select(CvModel)
                            .where(CvModel.id == offer.cv_id)
                            .with_for_update()
                            .execution_options(populate_existing=True)
                        )
                    )
                    .unique()
                    .scalar_one_or_none()
                )
                if cv is not None:
                    cv.status = CvStatus.HIRED
                    cv.updated_at = _now()
                session = (
                    (
                        await db.execute(
                            select(RecruitmentSessionModel)
                            .where(
                                RecruitmentSessionModel.id
                                == offer.recruitment_session_id
                            )
                            .with_for_update()
                            .execution_options(populate_existing=True)
                        )
                    )
                    .scalar_one()
                )
                session.hired_count = int(session.hired_count or 0) + 1
                session.updated_at = _now()

            candidate = await db.get(CandidateModel, offer.candidate_id)
            return _offer_response(offer, candidate)
