import unicodedata
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from modules.auth.presentation.dependencies import require_interview_participant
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


def _build_inline_content_disposition(file_name: str) -> str:
    cleaned = file_name.replace('\r', '').replace('\n', '').replace('"', '').strip()
    ascii_fallback = (
        unicodedata.normalize('NFKD', cleaned.replace('đ', 'd').replace('Đ', 'D'))
        .encode('ascii', 'ignore')
        .decode('ascii')
        .strip()
    )
    if not ascii_fallback or ascii_fallback.startswith('.'):
        ascii_fallback = f'cv{ascii_fallback}'
    utf8_encoded = quote(cleaned or ascii_fallback, safe='')
    return f'inline; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}'


@router.get(CV_FILE)
async def download_cv_file(
    id_: UUID,
    _: Annotated[User, Depends(require_interview_participant)],
    handler: FromDishka[DownloadCvFileHandler],
) -> Response:
    result = await handler.handle(id_)
    if not result:
        exc = result.unwrap_error()
        if isinstance(exc, Error):
            raise exc
        if isinstance(exc, GmailOAuthError):
            raise HTTPException(exc.status, exc.detail) from None
        raise exc

    payload = result.unwrap_value()
    return Response(
        content=payload.content,
        media_type=payload.media_type,
        headers={
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
            'Content-Disposition': _build_inline_content_disposition(payload.file_name),
        },
    )