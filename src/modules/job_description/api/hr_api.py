"""HR Manager API — /hr-manager/jds"""

from typing import Annotated, Literal
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from modules.auth.presentation.dependencies import require_hr_manager
from modules.job_description.dtos import (
    HrRecruitmentInfoRequest,
    JdResponse,
    UpdateStatusRequest,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.hr_service import HrManagerJdService
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response


async def _run(operation):
    try:
        return await operation
    except JdDomainError as e:
        raise HTTPException(e.status, e.detail) from None


router = APIRouter(
    prefix='/hr-manager/jds',
    tags=['hr-manager / jds'],
    route_class=DishkaRoute,
)


@router.get('')
async def list_jds(
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Literal[
        'PENDING_COMPLETION', 'COMPLETED', 'APPROVED', 'REJECTED', 'REQUESTED_CHANGES'
    ] | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await _run(
            service.list_jds(page, page_size, status, search.strip())
        ),
    }


@router.get('/session-summaries')
async def session_summaries(
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    jd_ids: Annotated[list[UUID], Query(min_length=1, max_length=100)],
) -> dict:
    """Tóm tắt phiên tuyển dụng cho danh sách JD ID.

    Mỗi JD trả về tổng số phiên và phiên đại diện (ưu tiên OPEN).
    """
    return {'success': True, 'data': await _run(service.session_summaries(jd_ids))}


@router.get('/{jd_id}')
async def get_jd(
    jd_id: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    return data_response(await _run(service.get_jd(jd_id)))


@router.patch('/{jd_id}/recruitment-info')
async def update_recruitment_info(
    jd_id: UUID,
    dto: HrRecruitmentInfoRequest,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    """Bổ sung thông tin liên lạc và phúc lợi. Chỉ khi JD đang PENDING_COMPLETION."""
    return data_response(
        await _run(service.update_recruitment_info(actor.id, jd_id, dto))
    )


@router.patch('/{jd_id}/status')
async def update_status(
    jd_id: UUID,
    dto: UpdateStatusRequest,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
) -> DataResponse[JdResponse]:
    """Chuyển trạng thái JD.

    - **COMPLETED**          : Xác nhận JD đủ thông tin (từ PENDING_COMPLETION).
    - **APPROVED**           : Phê duyệt JD (từ COMPLETED). `reason` tuỳ chọn.
    - **REJECTED**           : Từ chối JD. `reason` bắt buộc.
    - **REQUESTED_CHANGES**  : Yêu cầu HM chỉnh sửa. `reason` bắt buộc.
    """
    return data_response(
        await _run(
            service.update_status(
                actor.id,
                jd_id,
                dto,
                background_tasks=background_tasks,
            )
        )
    )


@router.get('/{jd_id}/pdf')
async def export_pdf(
    jd_id: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
):
    from fastapi.responses import Response
    from modules.recruitment_sessions.pdf import export_jd, JdError as PdfError
    from modules.recruitment_sessions.dtos import JdResponse as LegacyJdResponse

    jd = await _run(service._get_submitted_model(jd_id))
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


@router.get('/{jd_id}/history')
async def get_history(    jd_id: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[HrManagerJdService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    return {
        'success': True,
        'data': await _run(service.get_history(jd_id, page, page_size)),
    }
