from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Query, Response

from modules.email_cv.candidate_email_api import Actor, result
from modules.email_cv.candidate_email_dtos import SendCvPassedEmail
from modules.email_cv.draft_dtos import (
    CreateEmailDraft,
    EmailRevision,
    EmailStatus,
    UpdateEmailDraft,
)
from modules.email_cv.draft_service import EmailDraftService
from modules.email_cv.invitation_service import InterviewInvitationService

router = APIRouter(
    prefix='/cvs', tags=['interview-invitation-emails'], route_class=DishkaRoute
)


@router.post('/{cv_id}/emails/drafts', status_code=201)
async def create_draft(
    cv_id: UUID,
    dto: CreateEmailDraft,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
) -> dict[str, object]:
    return await result(service.create(actor, cv_id, dto), response)


@router.get('/{cv_id}/emails/{email_id}')
async def email_detail(
    cv_id: UUID,
    email_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
) -> dict[str, object]:
    return await result(service.detail(actor, cv_id, email_id), response)


@router.put('/{cv_id}/emails/{email_id}/draft')
async def update_draft(
    cv_id: UUID,
    email_id: UUID,
    dto: UpdateEmailDraft,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
) -> dict[str, object]:
    return await result(service.edit(actor, cv_id, email_id, dto), response)


@router.delete('/{cv_id}/emails/{email_id}/draft')
async def delete_draft(
    cv_id: UUID,
    email_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
    expected_revision: Annotated[int, Query(ge=1)],
) -> dict[str, object]:
    return await result(
        service.delete(actor, cv_id, email_id, expected_revision), response
    )


@router.post('/{cv_id}/emails/{email_id}/send', status_code=202)
async def send_draft(
    cv_id: UUID,
    email_id: UUID,
    dto: EmailRevision,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
) -> dict[str, object]:
    return await result(
        service.send(actor, cv_id, email_id, dto.expected_revision), response
    )


@router.post('/{cv_id}/emails/{email_id}/cancel')
async def cancel_email(
    cv_id: UUID,
    email_id: UUID,
    dto: EmailRevision,
    actor: Actor,
    response: Response,
    service: FromDishka[EmailDraftService],
) -> dict[str, object]:
    return await result(
        service.cancel(actor, cv_id, email_id, dto.expected_revision), response
    )


@router.get('/{cv_id}/emails/interview-invitation/preview')
async def preview(
    cv_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[InterviewInvitationService],
    template_id: UUID | None = None,
) -> dict[str, object]:
    return await result(service.preview(actor, cv_id, template_id), response)


@router.post('/{cv_id}/emails', status_code=202)
async def send(
    cv_id: UUID,
    dto: SendCvPassedEmail,
    actor: Actor,
    response: Response,
    service: FromDishka[InterviewInvitationService],
) -> dict[str, object]:
    return await result(service.enqueue(actor, cv_id, dto), response)


@router.get('/{cv_id}/emails')
async def history(
    cv_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[InterviewInvitationService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: EmailStatus | None = None,
) -> dict[str, object]:
    return await result(
        service.history(actor, cv_id, page, page_size, status), response
    )


@router.post('/{cv_id}/emails/{email_id}/retry', status_code=202)
async def retry(
    cv_id: UUID,
    email_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[InterviewInvitationService],
) -> dict[str, object]:
    return await result(service.retry(actor, cv_id, email_id), response)
