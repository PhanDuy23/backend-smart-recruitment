from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends

from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.use_cases.partial_update_candidate import (
    PartialUpdateCandidateHandler,
)
from modules.cv.application.use_cases.partial_update_cv import PartialUpdateCvHandler
from modules.cv.application.use_cases.update_cv_note import UpdateCvNoteHandler
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.partial_update import (
    PartialUpdateCandidateRequestDTO,
    PartialUpdateCvRequestDTO,
)
from modules.cv.presentation.dtos.cv_note import CvNoteDTO, UpdateCvNoteRequestDTO
from modules.cv.presentation.endpoints import CANDIDATE_PREFIX, CV_NOTE, CV_PREFIX
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

candidate_router = APIRouter(
    prefix=CANDIDATE_PREFIX,
    tags=['candidates'],
    route_class=DishkaRoute,
)

cv_profile_router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@candidate_router.patch('/{id_}')
async def partial_update_candidate(
    id_: UUID,
    dto: PartialUpdateCandidateRequestDTO,
    actor: Annotated[User, Depends(require_session_viewer)],
    handler: FromDishka[PartialUpdateCandidateHandler],
) -> DataResponse[CandidateDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(CandidateDTO.from_entity(result.unwrap_value()))


@cv_profile_router.patch(CV_NOTE)
async def update_cv_note(
    id_: UUID,
    dto: UpdateCvNoteRequestDTO,
    actor: Annotated[User, Depends(require_session_viewer)],
    handler: FromDishka[UpdateCvNoteHandler],
) -> DataResponse[CvNoteDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(CvNoteDTO.from_entity(result.unwrap_value()))


@cv_profile_router.patch('/{id_}')
async def partial_update_cv(
    id_: UUID,
    dto: PartialUpdateCvRequestDTO,
    actor: Annotated[User, Depends(require_session_viewer)],
    handler: FromDishka[PartialUpdateCvHandler],
) -> DataResponse[CvDetailDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(result.unwrap_value())
