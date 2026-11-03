from typing import Annotated
from urllib.parse import urlsplit

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse

from modules.auth.presentation.dependencies import require_hr, require_hr_manager
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.service import GmailOAuthService
from modules.email_cv.sync import GmailCvSyncService
from modules.email_cv.auto_sync import GmailAutoSyncService
from modules.users.domain.entities import User

router = APIRouter(prefix='/email-cv', tags=['email-cv'], route_class=DishkaRoute)
COOKIE = 'gmail_oauth_browser'
CALLBACK = '/api/v1/email-cv/oauth/callback'


@router.post('/sync')
async def sync_cvs(
    actor: Annotated[User, Depends(require_hr)],
    service: FromDishka[GmailCvSyncService],
    response: Response,
    max_messages: Annotated[int, Query(ge=1, le=50)] = 10,
    page_token: Annotated[str | None, Query(max_length=2048)] = None,
) -> dict:
    try:
        data = await service.sync(actor.id, max_messages, page_token)
    except GmailOAuthError as error:
        raise HTTPException(error.status, error.detail) from None
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': data}


@router.post('/oauth/start')
async def start_connection(
    response: Response,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailOAuthService],
) -> dict:
    try:
        authorization_url, browser = await service.start(actor.id)
    except GmailOAuthError as error:
        raise HTTPException(error.status, error.detail) from None
    response.set_cookie(
        COOKIE,
        browser,
        max_age=600,
        httponly=True,
        secure=urlsplit(service.config.redirect_uri).scheme == 'https',
        samesite='lax',
        path=CALLBACK,
    )
    response.headers['Cache-Control'] = 'no-store'
    return {
        'success': True,
        'data': {'authorization_url': authorization_url, 'expires_in': 600},
    }


@router.get('/oauth/callback')
async def oauth_callback(
    request: Request, service: FromDishka[GmailOAuthService]
) -> JSONResponse:
    # Google redirects without an ATS JWT. State + browser cookie + stored HR Manager
    # identity authorize this endpoint, not untrusted query user IDs.
    params = request.query_params
    request.scope['query_string'] = b''  # Avoid Uvicorn logging authorization codes.
    try:
        if any(len(params.getlist(key)) > 1 for key in ('state', 'code', 'error')):
            raise GmailOAuthError('Duplicate OAuth callback parameters.')
        state, code = params.get('state', ''), params.get('code')
        browser = request.cookies.get(COOKIE, '')
        if (
            not state
            or not browser
            or len(state) > 128
            or len(browser) > 128
            or (code and len(code) > 8192)
        ):
            raise GmailOAuthError(
                'Missing or invalid OAuth state/browser. Start again in the same browser.'
            )
        mailbox = await service.callback(state, browser, code, 'error' in params)
        result = JSONResponse(
            {'success': True, 'data': {'connected': True, 'mailbox': mailbox}}
        )
    except GmailOAuthError as error:
        result = JSONResponse(
            {'success': False, 'message': error.detail}, status_code=error.status
        )
    result.delete_cookie(COOKIE, path=CALLBACK)
    result.headers['Cache-Control'] = 'no-store'
    result.headers['Referrer-Policy'] = 'no-referrer'
    return result


@router.get('/connection')
async def connection_status(
    response: Response,
    actor: Annotated[User, Depends(require_hr_manager)],
    service: FromDishka[GmailOAuthService],
    auto_sync: FromDishka[GmailAutoSyncService],
) -> dict:
    try:
        data = await service.status()
        data['auto_sync'] = await auto_sync.status()
    except GmailOAuthError as error:
        raise HTTPException(error.status, error.detail) from None
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': data}


from modules.email_cv.intake_api import router as intake_router

router.include_router(intake_router)
