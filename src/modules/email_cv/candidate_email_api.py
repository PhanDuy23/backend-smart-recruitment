from typing import Annotated
from uuid import UUID
from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from modules.auth.presentation.dependencies import require_hr
from modules.email_cv.candidate_email_dtos import ScreeningDecision, SendCvPassedEmail
from modules.email_cv.candidate_email_service import CandidateEmailService
from modules.email_cv.google_client import GmailOAuthError
from modules.recruitment_sessions.service import JdError
from modules.users.domain.entities import User

router = APIRouter(
    prefix='/applications', tags=['candidate-emails'], route_class=DishkaRoute
)
Actor = Annotated[User, Depends(require_hr)]


async def result(operation, response):
    response.headers['Cache-Control'] = 'no-store'
    try:
        return {'success': True, 'data': await operation}
    except (JdError, GmailOAuthError) as error:
        raise HTTPException(error.status, str(error)) from None


@router.get('/{identity}/screening-result')
async def get_screening(
    identity: str,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
):
    return await result(service.result(actor, identity), response)


@router.post('/{identity}/screening-result')
async def screening(
    identity: str,
    dto: ScreeningDecision,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
):
    return await result(service.decide(actor, identity, dto), response)


@router.get('/{identity}/emails/cv-passed/preview')
async def preview(
    identity: str,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
):
    return await result(service.preview(actor, identity), response)


@router.post('/{identity}/emails/cv-passed', status_code=202)
async def send(
    identity: str,
    dto: SendCvPassedEmail,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
):
    return await result(service.enqueue(actor, identity, dto), response)


@router.get('/{identity}/emails')
async def history(
    identity: str,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await result(service.history(actor, identity, page, page_size), response)


@router.post('/{identity}/emails/{email_id}/retry', status_code=202)
async def retry(
    identity: str,
    email_id: UUID,
    actor: Actor,
    response: Response,
    service: FromDishka[CandidateEmailService],
):
    return await result(service.retry(actor, identity, email_id), response)
