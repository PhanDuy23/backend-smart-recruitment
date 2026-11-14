from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.use_cases.download_cv_file import DownloadCvFileHandler
from modules.cv.presentation.endpoints import CV_FILE, CV_PREFIX
from modules.email_cv.google_client import GmailOAuthError
from modules.users.domain.entities import User
from shared.domain.bases.error import Error

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.get(CV_FILE)
async def download_cv_file(
    id_: UUID,
    _: Annotated[User, Depends(require_session_viewer)],
    handler: FromDishka[DownloadCvFileHandler],
) -> Response:
    result = await handler.handle(id_)
    if not result:
        exc = result.unwrap_error()
        if isinstance(exc, GmailOAuthError):
            raise HTTPException(exc.status, str(exc)) from None
        if isinstance(exc, Error):
            raise HTTPException(exc.status, exc.detail) from None
        raise exc

    payload = result.unwrap_value()
    safe_name = payload.file_name.replace('"', '')
    return Response(
        content=payload.content,
        media_type=payload.media_type,
        headers={
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
            'Content-Disposition': f'inline; filename="{safe_name}"',
        },
    )