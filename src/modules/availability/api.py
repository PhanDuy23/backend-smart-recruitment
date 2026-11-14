from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query

from modules.auth.presentation.dependencies import require_availability_editor
from modules.availability.dtos import (
    AvailabilityScheduleListItem,
    AvailabilityScheduleResponse,
    CreateAvailabilityScheduleRequest,
    RecruitmentSessionAvailabilityResponse,
    UpdateAvailabilityScheduleRequest,
)
from modules.availability.service import AvailabilityError, AvailabilityScheduleService
from modules.users.domain.entities import User
from shared.presentation.responses import (
    DataResponse,
    MessageResponse,
    PaginatedResponse,
    data_response,
    message_response,
    paginated_response,
)

router = APIRouter(
    prefix='/availability-schedules',
    tags=['availability-schedules'],
    route_class=DishkaRoute,
)


async def run(operation):
    try:
        return await operation
    except AvailabilityError as error:
        raise HTTPException(error.status, error.detail) from None


@router.get('')
async def list_availability_schedules(
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[str | None, Query(pattern='^(active|archived)$')] = None,
) -> PaginatedResponse[AvailabilityScheduleListItem]:
    items, total = await run(
        service.list_own(actor, page=page, page_size=page_size, status=status)
    )
    return paginated_response(
        data=items,
        total=total,
        page=page,
        page_size=page_size,
        skip=(page - 1) * page_size,
    )


@router.get('/by-recruitment-session/{recruitment_session_id}')
async def get_availability_by_recruitment_session(
    recruitment_session_id: UUID,
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
    status: Annotated[str | None, Query(pattern='^(active|archived)$')] = None,
) -> DataResponse[RecruitmentSessionAvailabilityResponse]:
    return data_response(
        await run(
            service.get_by_recruitment_session(
                actor, recruitment_session_id, status=status
            )
        )
    )


@router.get('/{schedule_id}')
async def get_availability_schedule(
    schedule_id: UUID,
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
) -> DataResponse[AvailabilityScheduleResponse]:
    return data_response(await run(service.get_detail(actor, schedule_id)))


@router.patch('/{schedule_id}')
async def update_availability_schedule(
    schedule_id: UUID,
    dto: UpdateAvailabilityScheduleRequest,
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
) -> DataResponse[AvailabilityScheduleResponse]:
    return data_response(await run(service.update(actor, schedule_id, dto)))


@router.delete('/{schedule_id}')
async def delete_availability_schedule(
    schedule_id: UUID,
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
) -> MessageResponse:
    await run(service.delete(actor, schedule_id))
    return message_response('Đã xóa lịch rảnh.')


@router.post('', status_code=201)
async def create_availability_schedule(
    dto: CreateAvailabilityScheduleRequest,
    actor: Annotated[User, Depends(require_availability_editor)],
    service: FromDishka[AvailabilityScheduleService],
) -> DataResponse[AvailabilityScheduleResponse]:
    return data_response(await run(service.create(actor, dto)))