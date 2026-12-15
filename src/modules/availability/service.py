from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import and_, func, or_, select

from modules.availability.dtos import (
    AvailabilityScheduleListItem,
    AvailabilityScheduleResponse,
    AvailabilitySlotResponse,
    AvailabilitySlotUpsert,
    CreateAvailabilityScheduleRequest,
    RecruitmentSessionAvailabilityResponse,
    UpdateAvailabilityScheduleRequest,
)
from modules.availability.models import (
    UserAvailabilityScheduleModel,
    UserAvailabilitySlotModel,
)
from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.notifications.events import notify_availability
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


class AvailabilityError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        self.status = status
        self.detail = detail
        super().__init__(detail)


class AvailabilityScheduleService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    @staticmethod
    def _build_schedule_response(
        schedule: UserAvailabilityScheduleModel,
        slots: list[UserAvailabilitySlotModel],
    ) -> AvailabilityScheduleResponse:
        base = AvailabilityScheduleResponse.model_validate(schedule).model_dump(
            exclude={'slots'}
        )
        return AvailabilityScheduleResponse(
            **base,
            slots=[AvailabilitySlotResponse.model_validate(s) for s in slots],
        )

    async def _get_owned_schedule(
        self, session, actor: User, schedule_id: UUID, *, lock: bool = False
    ) -> UserAvailabilityScheduleModel:
        query = select(UserAvailabilityScheduleModel).where(
            UserAvailabilityScheduleModel.id == schedule_id,
            UserAvailabilityScheduleModel.user_id == actor.id,
        )
        if lock:
            query = query.with_for_update()
        schedule = (await session.execute(query)).scalar_one_or_none()
        if schedule is None:
            raise AvailabilityError(404, 'Không tìm thấy lịch rảnh.')
        return schedule

    async def list_own(
        self,
        actor: User,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
    ) -> tuple[list[AvailabilityScheduleListItem], int]:
        if status is not None and status not in ('active', 'archived'):
            raise AvailabilityError(400, "status phải là 'active' hoặc 'archived'.")
        async with self.conn.async_sessionmaker() as session:
            conditions = [UserAvailabilityScheduleModel.user_id == actor.id]
            if status is not None:
                conditions.append(UserAvailabilityScheduleModel.status == status)
            total = (
                await session.execute(
                    select(func.count())
                    .select_from(UserAvailabilityScheduleModel)
                    .where(*conditions)
                )
            ).scalar_one()
            offset = (page - 1) * page_size
            rows = (
                (
                    await session.execute(
                        select(UserAvailabilityScheduleModel)
                        .where(*conditions)
                        .order_by(
                            UserAvailabilityScheduleModel.created_at.desc(),
                            UserAvailabilityScheduleModel.id.desc(),
                        )
                        .offset(offset)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )
            items = [AvailabilityScheduleListItem.model_validate(row) for row in rows]
            return items, int(total or 0)

    async def get_detail(
        self, actor: User, schedule_id: UUID
    ) -> AvailabilityScheduleResponse:
        async with self.conn.async_sessionmaker() as session:
            schedule = await self._get_owned_schedule(session, actor, schedule_id)
            slots_map = await self._load_schedule_slots(session, [schedule_id])
            return self._build_schedule_response(
                schedule, slots_map.get(schedule_id, [])
            )

    async def _assert_recruitment_session_access(
        self, session, actor: User, recruitment_session_id: UUID
    ) -> None:
        row = (
            await session.execute(
                select(RecruitmentSessionModel, JobDescriptionModel)
                .join(
                    JobDescriptionModel,
                    JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                )
                .where(RecruitmentSessionModel.id == recruitment_session_id)
            )
        ).first()
        if row is None:
            raise AvailabilityError(404, 'Không tìm thấy phiên tuyển dụng.')
        rec, jd = row
        if actor.role == Role.HR and rec.assigned_hr_id != actor.id:
            raise AvailabilityError(404, 'Không tìm thấy phiên tuyển dụng.')
        if actor.role == Role.HIRING_MANAGER and (
            rec.hiring_manager_id != actor.id and jd.created_by != actor.id
        ):
            raise AvailabilityError(404, 'Không tìm thấy phiên tuyển dụng.')

    async def _load_schedule_slots(
        self, session, schedule_ids: list[UUID]
    ) -> dict[UUID, list[UserAvailabilitySlotModel]]:
        if not schedule_ids:
            return {}
        rows = (
            (
                await session.execute(
                    select(UserAvailabilitySlotModel)
                    .where(UserAvailabilitySlotModel.schedule_id.in_(schedule_ids))
                    .order_by(
                        UserAvailabilitySlotModel.schedule_id.asc(),
                        UserAvailabilitySlotModel.slot_date.asc(),
                        UserAvailabilitySlotModel.start_time.asc(),
                    )
                )
            )
            .scalars()
            .all()
        )
        grouped: dict[UUID, list[UserAvailabilitySlotModel]] = {
            sid: [] for sid in schedule_ids
        }
        for row in rows:
            grouped.setdefault(row.schedule_id, []).append(row)
        return grouped

    async def get_by_recruitment_session(
        self,
        actor: User,
        recruitment_session_id: UUID,
        *,
        status: str | None = None,
    ) -> RecruitmentSessionAvailabilityResponse:
        if status is not None and status not in ('active', 'archived'):
            raise AvailabilityError(400, "status phải là 'active' hoặc 'archived'.")
        async with self.conn.async_sessionmaker() as session:
            await self._assert_recruitment_session_access(
                session, actor, recruitment_session_id
            )
            personal_condition = and_(
                UserAvailabilityScheduleModel.recruitment_session_id.is_(None),
                UserModel.role == Role.TECHNICAL_INTERVIEWER,
                UserModel.is_active == True,  # noqa: E712
                UserModel.deleted_at.is_(None),
            )
            if status is None:
                personal_condition = and_(
                    personal_condition,
                    UserAvailabilityScheduleModel.status == 'active',
                )
            conditions = [
                or_(
                    UserAvailabilityScheduleModel.recruitment_session_id
                    == recruitment_session_id,
                    personal_condition,
                )
            ]
            if status is not None:
                conditions.append(UserAvailabilityScheduleModel.status == status)
            schedules = (
                (
                    await session.execute(
                        select(UserAvailabilityScheduleModel)
                        .join(
                            UserModel,
                            UserModel.id == UserAvailabilityScheduleModel.user_id,
                        )
                        .where(*conditions)
                        .order_by(
                            UserAvailabilityScheduleModel.created_at.desc(),
                            UserAvailabilityScheduleModel.id.desc(),
                        )
                    )
                )
                .scalars()
                .all()
            )
            schedule_ids = [s.id for s in schedules]
            slots_by_schedule = await self._load_schedule_slots(session, schedule_ids)
            return RecruitmentSessionAvailabilityResponse(
                recruitment_session_id=recruitment_session_id,
                schedules=[
                    self._build_schedule_response(
                        schedule,
                        slots_by_schedule.get(schedule.id, []),
                    )
                    for schedule in schedules
                ],
            )

    async def create(
        self, actor: User, dto: CreateAvailabilityScheduleRequest
    ) -> AvailabilityScheduleResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            if dto.recruitment_session_id is not None:
                await self._assert_recruitment_session_access(
                    session, actor, dto.recruitment_session_id
                )
            model = UserAvailabilityScheduleModel(
                user_id=actor.id,
                recruitment_session_id=dto.recruitment_session_id,
                name=dto.name,
                description=dto.description,
                timezone=dto.timezone,
                status='active',
            )
            session.add(model)
            await session.flush()

            slot_models: list[UserAvailabilitySlotModel] = []
            for slot in dto.slots:
                slot_models.append(
                    UserAvailabilitySlotModel(
                        schedule_id=model.id,
                        slot_date=slot.slot_date,
                        start_time=slot.start_time,
                        end_time=slot.end_time,
                    )
                )
            if slot_models:
                session.add_all(slot_models)
                await session.flush()

            await session.refresh(model)
            await notify_availability(
                session,
                session_ids={model.recruitment_session_id}
                if model.recruitment_session_id
                else set(),
                actor_id=actor.id,
                action='CREATED',
                schedule_id=model.id,
            )
            return self._build_schedule_response(model, slot_models)

    async def _sync_slots(
        self,
        session,
        schedule_id: UUID,
        slots_dto: list[AvailabilitySlotUpsert],
    ) -> None:
        existing_rows = (
            (
                await session.execute(
                    select(UserAvailabilitySlotModel).where(
                        UserAvailabilitySlotModel.schedule_id == schedule_id
                    )
                )
            )
            .scalars()
            .all()
        )
        existing_by_id = {row.id: row for row in existing_rows}
        keep_ids: set[UUID] = set()

        for slot_dto in slots_dto:
            if slot_dto.id is not None:
                row = existing_by_id.get(slot_dto.id)
                if row is None:
                    raise AvailabilityError(
                        404, 'Không tìm thấy khung giờ trong lịch này.'
                    )
                row.slot_date = slot_dto.slot_date
                row.start_time = slot_dto.start_time
                row.end_time = slot_dto.end_time
                keep_ids.add(slot_dto.id)
            else:
                session.add(
                    UserAvailabilitySlotModel(
                        schedule_id=schedule_id,
                        slot_date=slot_dto.slot_date,
                        start_time=slot_dto.start_time,
                        end_time=slot_dto.end_time,
                    )
                )

        for row in existing_rows:
            if row.id not in keep_ids:
                await session.delete(row)

    async def update(
        self,
        actor: User,
        schedule_id: UUID,
        dto: UpdateAvailabilityScheduleRequest,
    ) -> AvailabilityScheduleResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            schedule = await self._get_owned_schedule(
                session, actor, schedule_id, lock=True
            )

            old_session_id = schedule.recruitment_session_id
            previous_slots = await self._load_schedule_slots(session, [schedule_id])
            previous = self._availability_state(
                self._build_schedule_response(
                    schedule, previous_slots.get(schedule_id, [])
                )
            )

            fields = dto.model_fields_set
            if 'name' in fields:
                schedule.name = dto.name  # type: ignore[assignment]
            if 'description' in fields:
                schedule.description = dto.description
            if 'timezone' in fields:
                schedule.timezone = dto.timezone  # type: ignore[assignment]
            if 'status' in fields:
                schedule.status = dto.status  # type: ignore[assignment]
            if 'recruitment_session_id' in fields:
                if dto.recruitment_session_id is not None:
                    await self._assert_recruitment_session_access(
                        session, actor, dto.recruitment_session_id
                    )
                schedule.recruitment_session_id = dto.recruitment_session_id

            if dto.slots is not None:
                await self._sync_slots(session, schedule_id, dto.slots)

            await session.flush()
            await session.refresh(schedule)
            slots = (
                (
                    await session.execute(
                        select(UserAvailabilitySlotModel)
                        .where(UserAvailabilitySlotModel.schedule_id == schedule_id)
                        .order_by(
                            UserAvailabilitySlotModel.slot_date.asc(),
                            UserAvailabilitySlotModel.start_time.asc(),
                        )
                    )
                )
                .scalars()
                .all()
            )
            response = self._build_schedule_response(schedule, list(slots))
            current = self._availability_state(response)
            if previous != current:
                await notify_availability(
                    session,
                    session_ids={
                        sid
                        for sid in (old_session_id, schedule.recruitment_session_id)
                        if sid
                    },
                    actor_id=actor.id,
                    action='UPDATED',
                    schedule_id=schedule.id,
                )
            return response

    async def delete(self, actor: User, schedule_id: UUID) -> None:
        async with self.conn.async_sessionmaker() as session, session.begin():
            schedule = await self._get_owned_schedule(
                session, actor, schedule_id, lock=True
            )
            await notify_availability(
                session,
                session_ids={schedule.recruitment_session_id}
                if schedule.recruitment_session_id
                else set(),
                actor_id=actor.id,
                action='DELETED',
                schedule_id=schedule.id,
            )
            await session.delete(schedule)

    @staticmethod
    def _availability_state(response: AvailabilityScheduleResponse) -> dict:
        state = response.model_dump(
            mode='json', exclude={'created_at', 'updated_at', 'slots'}
        )
        # Replacing slots with identical times is not a new availability event.
        state['slots'] = sorted(
            (
                slot.slot_date.isoformat(),
                slot.start_time.isoformat(),
                slot.end_time.isoformat(),
            )
            for slot in response.slots
        )
        return state
