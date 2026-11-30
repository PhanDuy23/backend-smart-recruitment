from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from modules.company.models import CompanyProfileModel
from modules.email_cv.template_dtos import SaveEmailTemplate
from modules.email_cv.template_model import EmailTemplateModel
from modules.recruitment_sessions.service import JdError
from modules.users.domain.entities import User
from modules.users.domain.enums import Role


def template_data(row: EmailTemplateModel) -> dict[str, object]:
    return {
        key: getattr(row, key)
        for key in (
            'id',
            'name',
            'kind',
            'subject',
            'body',
            'is_active',
            'is_default',
            'created_by',
            'updated_by',
            'created_at',
            'updated_at',
        )
    }


class EmailTemplateService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    @staticmethod
    def manager(actor: User) -> None:
        if actor.role != Role.HR_MANAGER:
            raise JdError(403, 'Chỉ HR Manager được quản lý mẫu email.')

    @staticmethod
    async def lock_settings(db: AsyncSession) -> None:
        # Serialize template writes/default changes on the shared company settings.
        company = (
            await db.execute(
                select(CompanyProfileModel.id)
                .order_by(CompanyProfileModel.id)
                .limit(1)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if company is None:
            raise JdError(409, 'Cần cấu hình công ty trước khi quản lý mẫu email.')

    async def listing(
        self, actor: User, page: int, page_size: int, include_inactive: bool
    ) -> dict[str, object]:
        if actor.role not in (Role.HR, Role.HR_MANAGER):
            raise JdError(403, 'Không có quyền xem mẫu email.')
        if include_inactive:
            self.manager(actor)
        async with self.conn.async_sessionmaker() as db:
            query = select(EmailTemplateModel)
            if not include_inactive:
                query = query.where(EmailTemplateModel.is_active.is_(True))
            rows = (
                (
                    await db.execute(
                        query.order_by(
                            EmailTemplateModel.is_default.desc(),
                            EmailTemplateModel.created_at.desc(),
                            EmailTemplateModel.id,
                        )
                        .offset((page - 1) * page_size)
                        .limit(page_size + 1)
                    )
                )
                .scalars()
                .all()
            )
            return {
                'items': [template_data(row) for row in rows[:page_size]],
                'page': page,
                'page_size': page_size,
                'has_next': len(rows) > page_size,
            }

    async def save(
        self, actor: User, dto: SaveEmailTemplate, identity: UUID | None = None
    ) -> dict[str, object]:
        self.manager(actor)
        async with self.conn.async_sessionmaker() as db, db.begin():
            await self.lock_settings(db)
            if identity:
                row = await db.get(EmailTemplateModel, identity)
                if row is None:
                    raise JdError(404, 'Không tìm thấy mẫu email.')
                if row.is_default and not dto.is_active:
                    raise JdError(
                        409, 'Chọn mẫu mặc định khác trước khi ngừng dùng mẫu này.'
                    )
            else:
                row = EmailTemplateModel(created_by=actor.id, is_default=False)
                db.add(row)
            for key, value in dto.model_dump().items():
                setattr(row, key, value)
            row.updated_by = actor.id
            await db.flush()
            await db.refresh(row)
            return template_data(row)

    async def make_default(self, actor: User, identity: UUID) -> dict[str, object]:
        self.manager(actor)
        try:
            async with self.conn.async_sessionmaker() as db, db.begin():
                await self.lock_settings(db)
                row = await db.get(EmailTemplateModel, identity)
                if row is None:
                    raise JdError(404, 'Không tìm thấy mẫu email.')
                if not row.is_active:
                    raise JdError(409, 'Mẫu đã ngừng dùng, không thể đặt mặc định.')
                await db.execute(
                    update(EmailTemplateModel)
                    .where(
                        EmailTemplateModel.kind == row.kind,
                        EmailTemplateModel.is_default.is_(True),
                    )
                    .values(is_default=False, updated_by=actor.id)
                )
                row.is_default = True
                row.updated_by = actor.id
                await db.flush()
                await db.refresh(row)
                return template_data(row)
        except IntegrityError:
            raise JdError(
                409, 'Mẫu mặc định vừa thay đổi, tải lại danh sách.'
            ) from None
