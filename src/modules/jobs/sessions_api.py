from typing import Annotated
from uuid import UUID
from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query
from modules.auth.presentation.dependencies import get_current_user, require_hr_manager
from modules.jobs.api import run
from modules.jobs.dtos import (
    CreateSessionRequest,
    SessionCvDecisionRequest,
    SessionDetailResponse,
    SessionResponse,
    UpdateSessionRequest,
)
from modules.jobs.sessions_service import RecruitmentSessionService
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from shared.presentation.responses import DataResponse, data_response
from fastapi.responses import Response
from modules.email_cv.intake import GmailIntakeService
from modules.email_cv.google_client import GmailOAuthError


async def require_session_viewer(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role not in (Role.HR_MANAGER, Role.HR, Role.HIRING_MANAGER):
        raise HTTPException(
            status_code=403,
            detail='Chức năng dành cho HR Manager, HR hoặc Hiring Manager.',
        )
    return user


router = APIRouter(
    prefix='/recruitment-sessions',
    tags=['recruitment-sessions'],
    route_class=DishkaRoute,
)


@router.get('/options')
async def get_session_options(
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
) -> dict:
    return {
        'success': True,
        'data': await run(service.form_options(actor)),
    }


@router.post('', status_code=201)
async def create_session(
    dto: CreateSessionRequest,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[RecruitmentSessionService],
) -> DataResponse[SessionResponse]:
    return data_response(await run(service.create(dto)))


@router.get('')
async def list_sessions(
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: str | None = None,
    jd_id: UUID | None = None,
    assigned_hr_id: UUID | None = None,
    intake_code: str | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await run(
            service.listing(
                actor=actor,
                page=page,
                page_size=page_size,
                status=status,
                jd_id=jd_id,
                assigned_hr_id=assigned_hr_id,
                intake_code=intake_code,
                search=search.strip(),
            )
        ),
    }


@router.get('/{identity}/cvs')
async def list_session_cvs(
    identity: UUID,
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
    status: str | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
) -> dict:
    return {
        'success': True,
        'data': await run(
            service.list_session_cvs(
                actor=actor,
                identity=identity,
                status=status,
                search=search.strip(),
            )
        ),
    }


@router.get('/{identity}/jd/pdf')
async def export_session_pdf(
    identity: UUID,
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
) -> Response:
    from modules.jobs.pdf import export_session_jd

    jd, detail = await run(service.publication(actor, identity))
    content = await run(
        export_session_jd(
            jd,
            detail.application_email,
            detail.application_deadline,
            detail.intake_code,
        )
    )
    return Response(
        content,
        media_type='application/pdf',
        headers={
            'Cache-Control': 'no-store',
            'Content-Disposition': f'inline; filename="JD-{detail.intake_code}.pdf"',
        },
    )


@router.get('/{identity}/cvs/{import_id}/file')
async def get_session_cv_file(
    identity: UUID,
    import_id: str,
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
    intake: FromDishka[GmailIntakeService],
) -> Response:
    await run(service.detail(actor, identity))
    try:
        item = await intake.detail(import_id)
        if item['recruitment_session_id'] != str(identity):
            raise HTTPException(404, 'Không tìm thấy CV trong phiên này.')
        content, filename = await intake.file(import_id)
    except GmailOAuthError as error:
        raise HTTPException(error.status, str(error)) from error
    return Response(
        content=content,
        media_type='application/pdf'
        if filename.lower().endswith('.pdf')
        else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'},
    )


@router.post('/{identity}/cvs/{import_id}/decision')
async def decide_session_cv(
    identity: UUID,
    import_id: str,
    dto: SessionCvDecisionRequest,
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
) -> dict:
    return {
        'success': True,
        'data': await run(
            service.decide_session_cv(
                actor=actor,
                identity=identity,
                import_id=import_id,
                action=dto.action,
                reason=dto.reason,
            )
        ),
    }


@router.get('/{identity}')
async def get_session(
    identity: UUID,
    actor: Annotated[User, Depends(require_session_viewer)],
    service: FromDishka[RecruitmentSessionService],
) -> DataResponse[SessionDetailResponse]:
    return data_response(await run(service.detail(actor, identity)))


@router.patch('/{identity}')
async def update_session(
    identity: UUID,
    dto: UpdateSessionRequest,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[RecruitmentSessionService],
) -> DataResponse[SessionResponse]:
    return data_response(await run(service.update(identity, dto)))


@router.post('/{identity}/close')
async def close_session(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[RecruitmentSessionService],
) -> DataResponse[SessionResponse]:
    return data_response(await run(service.close(identity)))


@router.delete('/{identity}')
async def delete_session(
    identity: UUID,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[RecruitmentSessionService],
) -> dict:
    await run(service.delete(identity))
    return {
        'success': True,
        'message': 'Đã xóa phiên tuyển dụng thành công.',
    }
