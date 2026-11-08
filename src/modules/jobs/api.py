from typing import Annotated
from uuid import UUID
from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from modules.auth.presentation.dependencies import get_current_user
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from modules.jobs.dtos import CreateJd, UpdateJd, JdStatus, JdResponse
from modules.jobs.service import JdService, JdError
from shared.presentation.responses import DataResponse, data_response


async def require_hiring_manager(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != Role.HIRING_MANAGER:
        raise HTTPException(403, 'Chức năng dành cho Hiring Manager.')
    return user


router = APIRouter(
    prefix='/hiring-manager/jds', tags=['hiring-manager-jds'], route_class=DishkaRoute
)


async def run(operation):
    try:
        return await operation
    except JdError as error:
        raise HTTPException(error.status, error.detail) from None


@router.post('', status_code=201)
async def create_jd(
    dto: CreateJd,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.create(actor.id, dto)))


@router.get('')
async def list_jds(
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: JdStatus | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await run(
            service.listing(actor.id, page, page_size, status, search.strip())
        ),
    }


@router.get('/{identity}')
async def get_jd(
    identity: UUID,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.detail(actor.id, identity)))


@router.patch('/{identity}')
async def update_jd(
    identity: UUID,
    dto: UpdateJd,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
) -> DataResponse[JdResponse]:
    return data_response(await run(service.update(actor.id, identity, dto)))


@router.post('/{identity}/submit')
async def submit_jd(
    identity: UUID,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
    background_tasks: BackgroundTasks,
) -> DataResponse[JdResponse]:
    return data_response(
        await run(
            service.submit(actor.id, identity, background_tasks=background_tasks)
        )
    )


@router.delete('/{identity}')
async def delete_jd(
    identity: UUID,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
) -> dict:
    await run(service.delete_draft(actor.id, identity))
    return {'success': True, 'message': 'Đã xóa bản nháp JD.'}


@router.get('/{identity}/pdf')
async def export_pdf(
    identity: UUID,
    actor: Annotated[User, Depends(require_hiring_manager)],
    service: FromDishka[JdService],
):
    from fastapi import Response
    from modules.jobs.pdf import export_jd

    jd = await run(service.detail(actor.id, identity))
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
