from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlactive import DBConnection
from sqlalchemy import select

from modules.auth.presentation.dependencies import (
    require_interview_participant,
    require_session_viewer,
)
from modules.cv.application.use_cases.partial_update_candidate import (
    PartialUpdateCandidateHandler,
)
from modules.cv.application.use_cases.partial_update_cv import PartialUpdateCvHandler
from modules.cv.application.use_cases.update_cv_interview_schedule import (
    UpdateCvInterviewScheduleHandler,
)
from modules.cv.application.use_cases.update_cv_note import UpdateCvNoteHandler
from modules.cv.application.use_cases.update_cv_status import UpdateCvStatusHandler
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_interview_schedule import (
    CvInterviewScheduleDTO,
    UpdateCvInterviewScheduleRequestDTO,
)
from modules.cv.presentation.dtos.cv_note import CvNoteDTO, UpdateCvNoteRequestDTO
from modules.cv.presentation.dtos.cv_status import CvStatusDTO, UpdateCvStatusRequestDTO
from modules.cv.presentation.dtos.partial_update import (
    PartialUpdateCandidateRequestDTO,
    PartialUpdateCvRequestDTO,
)
from modules.cv.presentation.endpoints import (
    CANDIDATE_PREFIX,
    CV_INTERVIEW_SCHEDULE,
    CV_NOTE,
    CV_PREFIX,
    CV_STATUS,
)
from modules.recruitment_sessions.models import RecruitmentSessionModel
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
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


async def require_cv_editor(
    id_: UUID,
    request: Request,
    actor: Annotated[User, Depends(require_session_viewer)],
) -> User:
    return await _check_cv_assignment(id_, request, actor)


async def require_cv_note_editor(
    id_: UUID,
    request: Request,
    actor: Annotated[User, Depends(require_interview_participant)],
) -> User:
    return await _check_cv_assignment(id_, request, actor)


async def _check_cv_assignment(id_: UUID, request: Request, actor: User) -> User:
    # A link or open tab from before a handoff must not retain HR write access,
    # and CLOSED sessions must reject all CV write operations with 409 Conflict.
    conn = await request.state.dishka_container.get(DBConnection)
    async with conn.async_sessionmaker() as db:
        row = (
            await db.execute(
                select(
                    RecruitmentSessionModel.assigned_hr_id,
                    RecruitmentSessionModel.status,
                )
                .join(
                    CvModel,
                    CvModel.recruitment_session_id == RecruitmentSessionModel.id,
                )
                .where(CvModel.id == id_, CvModel.deleted_at.is_(None))
            )
        ).first()
    if row is None:
        if actor.role == Role.HR:
            raise HTTPException(404, 'Không tìm thấy hồ sơ trong phiên phụ trách.')
        return actor
    assigned_hr_id, session_status = row
    if actor.role == Role.HR and assigned_hr_id != actor.id:
        raise HTTPException(404, 'Không tìm thấy hồ sơ trong phiên phụ trách.')
    if session_status != 'OPEN':
        raise HTTPException(
            409,
            'Phiên tuyển dụng đã kết thúc, không thể thao tác trên hồ sơ này.',
        )
    return actor


@cv_profile_router.patch(CV_NOTE)
async def update_cv_note(
    id_: UUID,
    dto: UpdateCvNoteRequestDTO,
    actor: Annotated[User, Depends(require_cv_note_editor)],
    handler: FromDishka[UpdateCvNoteHandler],
) -> DataResponse[CvNoteDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(CvNoteDTO.from_entity(result.unwrap_value()))


@cv_profile_router.patch(CV_INTERVIEW_SCHEDULE)
async def update_cv_interview_schedule(
    id_: UUID,
    dto: UpdateCvInterviewScheduleRequestDTO,
    actor: Annotated[User, Depends(require_cv_editor)],
    handler: FromDishka[UpdateCvInterviewScheduleHandler],
) -> DataResponse[CvInterviewScheduleDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(CvInterviewScheduleDTO.from_entity(result.unwrap_value()))


@cv_profile_router.patch(CV_STATUS)
async def update_cv_status(
    id_: UUID,
    dto: UpdateCvStatusRequestDTO,
    actor: Annotated[User, Depends(require_cv_editor)],
    handler: FromDishka[UpdateCvStatusHandler],
) -> DataResponse[CvStatusDTO]:
    result = await handler.handle(id_, actor.id, dto)
    if not result:
        raise result.unwrap_error()
    return data_response(CvStatusDTO.from_entity(result.unwrap_value()))


@cv_profile_router.patch('/{id_}')
async def partial_update_cv(
    id_: UUID,
    dto: PartialUpdateCvRequestDTO,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(require_cv_editor)],
    handler: FromDishka[PartialUpdateCvHandler],
) -> DataResponse[CvDetailDTO]:
    result = await handler.handle(
        id_, actor.id, dto, background_tasks=background_tasks
    )
    if not result:
        raise result.unwrap_error()
    return data_response(result.unwrap_value())
