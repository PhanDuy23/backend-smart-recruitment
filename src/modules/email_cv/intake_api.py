from typing import Annotated, Literal
from uuid import UUID
from urllib.parse import quote
from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator
from modules.auth.presentation.dependencies import require_hr_manager
from modules.users.domain.entities import User
from modules.email_cv.intake import GmailIntakeService
from modules.email_cv.google_client import GmailOAuthError

# HR assignment visibility is intentionally deferred; do not expose the queue publicly.
router = APIRouter(prefix='/intake', route_class=DishkaRoute)


class IntakeDecision(BaseModel):
    action: Literal['assign', 'reject']
    session_id: UUID | None = None
    reason: str = Field(default='', max_length=2000)

    @model_validator(mode='after')
    def check_decision(self):
        self.reason = self.reason.strip()
        if self.action == 'assign' and self.session_id is None:
            raise ValueError('Chọn phiên tuyển dụng.')
        if self.action == 'reject' and not self.reason:
            raise ValueError('Nhập lý do CV không hợp lệ.')
        if self.action != 'assign' and self.session_id is not None:
            raise ValueError('Gán phiên trước khi tiếp nhận CV.')
        return self


async def result(operation):
    try:
        return await operation
    except GmailOAuthError as error:
        raise HTTPException(error.status, error.detail) from None


@router.get('/sessions')
async def sessions(
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailIntakeService],
    response: Response,
) -> dict:
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': await result(service.sessions())}


@router.get('')
async def listing(
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailIntakeService],
    response: Response,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Literal[
        'UNCLASSIFIED', 'UNASSIGNED', 'PENDING_REVIEW', 'ACCEPTED', 'INVALID'
    ]
    | None = None,
    search: Annotated[str, Query(max_length=200)] = '',
    view: Literal['needs_attention', 'routed', 'discarded'] = 'needs_attention',
) -> dict:
    response.headers['Cache-Control'] = 'no-store'
    return {
        'success': True,
        'data': await result(
            service.listing(page, page_size, status, search.strip(), view)
        ),
    }


@router.get('/{identity}')
async def detail(
    identity: str,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailIntakeService],
    response: Response,
) -> dict:
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': await result(service.detail(identity))}


@router.post('/{identity}/decision')
async def decision(
    identity: str,
    dto: IntakeDecision,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailIntakeService],
    response: Response,
) -> dict:
    await result(
        service.change(identity, actor.id, dto.action, dto.reason, dto.session_id)
    )
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': await result(service.detail(identity))}


@router.get('/{identity}/file')
async def file(
    identity: str,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailIntakeService],
) -> Response:
    content, filename = await result(service.file(identity))
    return Response(
        content,
        media_type='application/pdf'
        if filename.lower().endswith('.pdf')
        else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        headers={
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
            'Content-Disposition': "attachment; filename*=UTF-8''"
            + quote(filename, safe=''),
        },
    )
