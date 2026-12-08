"""Hiring Manager API — /hiring-manager/jds"""

from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from modules.auth.presentation.dependencies import get_current_user
from modules.job_description.dtos import (
    AutoFillJdRequest,
    AutoFillJdResponse,
    CreateJdRequest,
    JdResponse,
    JdStatus,
    UpdateJdRequest,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.hm_service import HiringManagerJdService
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from shared.presentation.responses import DataResponse, MessageResponse, data_response, message_response


async def _require_hiring_manager(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != Role.HIRING_MANAGER:
        raise HTTPException(403, 'Chức năng dành cho Hiring Manager.')
    return user


async def _run(operation):
    try:
        return await operation
    except JdDomainError as e:
        raise HTTPException(e.status, e.detail) from None


router = APIRouter(
    prefix='/hiring-manager/jds',
    tags=['hiring-manager / jds'],
    route_class=DishkaRoute,
)


@router.get('')
async def list_jds(
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: JdStatus | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await _run(
            service.list_jds(actor.id, page, page_size, status, search.strip())
        ),
    }


@router.post('', status_code=201)
async def create_jd(
    dto: CreateJdRequest,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(
        await _run(
            service.create(actor.id, dto, background_tasks=background_tasks)
        )
    )


@router.post('/auto-fill', status_code=200)
async def auto_fill_jd(
    dto: AutoFillJdRequest,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> DataResponse[AutoFillJdResponse]:
    """Trích xuất thông tin JD từ description thô.

    Trả về JdResponse với các trường được điền tự động.
    Dữ liệu chưa được lưu vào DB — HM xem xét rồi gọi POST / để tạo chính thức.
    """
    return data_response(await _run(service.auto_fill(actor.id, dto)))


@router.get('/{jd_id}')
async def get_jd(
    jd_id: UUID,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await _run(service.get_jd(actor.id, jd_id)))


@router.patch('/{jd_id}')
async def update_jd(
    jd_id: UUID,
    dto: UpdateJdRequest,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(
        await _run(
            service.update(
                actor.id,
                jd_id,
                dto,
                background_tasks=background_tasks,
            )
        )
    )


@router.post('/{jd_id}/submit')
async def submit_jd(
    jd_id: UUID,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> DataResponse[JdResponse]:
    """Gửi JD cho HR xem xét. Idempotent nếu đã PENDING_COMPLETION."""
    return data_response(await _run(service.submit(actor.id, jd_id)))


@router.delete('/{jd_id}', status_code=200)
async def delete_jd(
    jd_id: UUID,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
) -> MessageResponse:
    await _run(service.delete(actor.id, jd_id))
    return message_response('Đã xóa bản nháp JD.')


@router.get('/{jd_id}/pdf')
async def export_pdf(
    jd_id: UUID,
    actor: Annotated[User, Depends(_require_hiring_manager)],
    service: FromDishka[HiringManagerJdService],
):
    from fastapi.responses import Response
    from modules.recruitment_sessions.pdf import export_jd, JdError as PdfError
    from modules.recruitment_sessions.dtos import JdResponse as LegacyJdResponse

    jd = await _run(service._get_jd_model(actor.id, jd_id))
    # Map ORM model sang legacy JdResponse để tái dùng pdf.py
    legacy = LegacyJdResponse(
        id=jd.id,
        role=jd.role,
        level=jd.level,
        skills=jd.skills or [],
        description=jd.description,
        required_experience=jd.required_experience or '',
        min_experience_months=jd.min_experience_months,
        status=jd.status,
        created_by=jd.created_by,
        created_at=jd.created_at,
        updated_at=jd.updated_at,
        contact_email=jd.contact_email,
        contact_phone=jd.contact_phone,
        application_instructions=jd.application_instructions,
        benefits=jd.benefits,
        employment_type=jd.employment_type,
        work_location=jd.work_location,
        work_mode=jd.work_mode,
        reason=jd.reason,
    )
    try:
        content = await export_jd(legacy)
    except PdfError as e:
        raise HTTPException(e.status, e.detail) from None
    return Response(
        content,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="JD-{jd_id}.pdf"',
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
        },
    )
