from datetime import UTC, datetime
from uuid import UUID
from sqlalchemy import func, or_, select
from sqlactive import DBConnection
from modules.jobs.models import JobDescriptionModel, JdApprovalEventModel
from modules.jobs.dtos import CreateJd, UpdateJd, JdResponse


class JdError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail
        super().__init__(detail)


class JdService:
    def __init__(self, conn: DBConnection):
        self.conn = conn

    async def create(self, actor: UUID, dto: CreateJd) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = JobDescriptionModel(
                **dto.model_dump(), status='DRAFT', created_by=actor
            )
            session.add(jd)
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def listing(
        self, actor: UUID, page: int, page_size: int, status: str | None, search: str
    ):
        conditions = [JobDescriptionModel.created_by == actor]
        if status:
            conditions.append(JobDescriptionModel.status == status)
        if search:
            pattern = (
                '%'
                + search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
                + '%'
            )
            conditions.append(
                or_(
                    JobDescriptionModel.role.ilike(pattern, escape='!'),
                    JobDescriptionModel.description.ilike(pattern, escape='!'),
                )
            )
        async with self.conn.async_sessionmaker() as session:
            total = (
                await session.execute(
                    select(func.count())
                    .select_from(JobDescriptionModel)
                    .where(*conditions)
                )
            ).scalar_one()
            items = (
                (
                    await session.execute(
                        select(JobDescriptionModel)
                        .where(*conditions)
                        .order_by(
                            JobDescriptionModel.created_at.desc(),
                            JobDescriptionModel.id,
                        )
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )
            return dict(
                items=[JdResponse.model_validate(jd) for jd in items],
                total=total,
                page=page,
                page_size=page_size,
            )

    async def owned(self, session, actor: UUID, identity: UUID, lock=False):
        query = select(JobDescriptionModel).where(
            JobDescriptionModel.id == identity, JobDescriptionModel.created_by == actor
        )
        if lock and session.bind.dialect.name != "sqlite":
            query = query.with_for_update()
        jd = (await session.execute(query)).scalar_one_or_none()
        if jd is None:
            raise JdError(404, 'Không tìm thấy JD của bạn.')
        return jd

    async def detail(self, actor: UUID, identity: UUID) -> JdResponse:
        async with self.conn.async_sessionmaker() as session:
            return JdResponse.model_validate(await self.owned(session, actor, identity))

    async def update(self, actor: UUID, identity: UUID, dto: UpdateJd) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.owned(session, actor, identity, lock=True)
            if jd.status not in ('DRAFT', 'REQUESTED_CHANGES'):
                raise JdError(
                    409,
                    'Chỉ được sửa JD đang nháp hoặc có yêu cầu chỉnh sửa. JD đã gửi HR Manager bị khóa chỉnh sửa.',
                )
            for key, value in dto.model_dump(exclude_unset=True).items():
                setattr(jd, key, value)
            jd.updated_at = datetime.now(UTC)
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def submit(self, actor: UUID, identity: UUID) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.owned(session, actor, identity, lock=True)
            if jd.status == 'PENDING_COMPLETION':
                return JdResponse.model_validate(jd)
            if jd.status not in ('DRAFT', 'REQUESTED_CHANGES'):
                raise JdError(409, 'Chỉ được gửi JD đang nháp hoặc có yêu cầu chỉnh sửa.')
            if (
                not all(
                    str(getattr(jd, field)).strip()
                    for field in ('role', 'level', 'description', 'required_experience')
                )
                or not jd.skills
                or any(not isinstance(s, str) or not s.strip() for s in jd.skills)
            ):
                raise JdError(
                    422,
                    'Điền đủ vị trí, cấp bậc, mô tả, kỹ năng và yêu cầu kinh nghiệm trước khi gửi.',
                )
            jd.status = 'PENDING_COMPLETION'
            jd.updated_at = datetime.now(UTC)
            session.add(
                JdApprovalEventModel(
                    jd_id=jd.id,
                    actor_id=actor,
                    action='SUBMITTED',
                    reason='HM gửi HR Manager bổ sung thông tin tuyển dụng.',
                    created_at=datetime.now(UTC),
                )
            )
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def delete_draft(self, actor: UUID, identity: UUID) -> None:
        from sqlalchemy import exists
        from sqlalchemy.exc import IntegrityError
        from modules.jobs.models import RecruitmentSessionModel

        try:
            async with self.conn.async_sessionmaker() as session, session.begin():
                jd = await self.owned(session, actor, identity, lock=True)
                if jd.status != 'DRAFT':
                    raise JdError(409, 'Chỉ được xóa JD đang nháp.')
                for model in (RecruitmentSessionModel, JdApprovalEventModel):
                    if (
                        await session.execute(
                            select(exists().where(model.jd_id == identity))
                        )
                    ).scalar_one():
                        raise JdError(
                            409,
                            'JD đã có phiên tuyển dụng hoặc lịch sử xử lý, không thể xóa.',
                        )
                await session.delete(jd)
                await session.flush()
        except IntegrityError:
            raise JdError(409, 'JD có dữ liệu liên quan, không thể xóa.') from None
