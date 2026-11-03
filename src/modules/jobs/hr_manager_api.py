from typing import Annotated, Literal
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query

from modules.auth.presentation.dependencies import require_hr_manager
from modules.jobs.api import run
from modules.jobs.dtos import (
    ApproveJdRequest,
    JdResponse,
    RecruitmentInfoUpdate,
    RejectJdRequest,
    RequestChangesJdRequest,
)
from modules.jobs.hr_manager_service import HrManagerJdService
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/hr-manager/jds', tags=['hr-manager-jds'], route_class=DishkaRoute
)


@router.get('')
async def list_jds(
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Literal[
        'PENDING_COMPLETION', 'COMPLETED', 'APPROVED', 'REJECTED', 'REQUESTED_CHANGES'
    ]
    | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await run(
            service.manager_list(page, page_size, status, search.strip())
        ),
    }


@router.get('/session-summaries')
async def session_summaries(
    _actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    jd_ids: Annotated[list[UUID], Query(min_length=1, max_length=100)],
) -> dict:
    return {'success': True, 'data': await run(service.session_summaries(jd_ids))}


@router.get('/{identity}')
async def detail(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.manager_detail(identity)))


@router.patch('/{identity}/recruitment-info')
async def update_info(
    identity: UUID,
    dto: RecruitmentInfoUpdate,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.recruitment_update(actor.id, identity, dto)))


@router.post('/{identity}/complete')
async def complete(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.complete(actor.id, identity)))


@router.post('/{identity}/approve')
async def approve(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    dto: ApproveJdRequest | None = None,
) -> DataResponse[JdResponse]:
    reason = dto.reason if dto else None
    return data_response(await run(service.approve(actor.id, identity, reason)))


@router.post('/{identity}/reject')
async def reject(
    identity: UUID,
    dto: RejectJdRequest,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.reject(actor.id, identity, dto.reason)))


@router.post('/{identity}/request-changes')
async def request_changes(
    identity: UUID,
    dto: RequestChangesJdRequest,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(
        await run(service.request_changes(actor.id, identity, dto.reason))
    )


@router.get('/{identity}/history')
async def history(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    return {
        'success': True,
        'data': await run(service.history(identity, page, page_size)),
    }


@router.get('/{identity}/pdf')
async def export_pdf(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
):
    from fastapi import Response

    from modules.jobs.pdf import export_jd

    jd = await run(service.manager_detail(identity))
    content = await run(export_jd(jd))
    return Response(
        content,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="JD-{identity}.pdf"',
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
        },
    )
