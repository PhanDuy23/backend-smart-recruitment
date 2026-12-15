from __future__ import annotations

from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.exceptions import CvNotFoundError
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.presentation.dtos.cv_interview_schedule import (
    UpdateCvInterviewScheduleRequestDTO,
)


class UpdateCvInterviewScheduleHandler:
    def __init__(self, cv_repo: CvRepositoryABC) -> None:
        self._cv_repo = cv_repo

    async def handle(
        self,
        cv_id: UUID,
        actor_id: UUID,
        dto: UpdateCvInterviewScheduleRequestDTO,
    ) -> Result[Cv, Exception]:
        entity = await self._cv_repo.get_by_id(cv_id)
        if entity is None:
            return Err(CvNotFoundError(cv_id))

        fields_set = dto.model_fields_set
        if dto.interview_schedule is None:
            next_mode = dto.interview_mode if 'interview_mode' in fields_set else None
            next_location = (
                dto.interview_location if 'interview_location' in fields_set else None
            )
        else:
            next_mode = (
                dto.interview_mode
                if 'interview_mode' in fields_set
                else entity.interview_mode
            )
            next_location = (
                dto.interview_location
                if 'interview_location' in fields_set
                else entity.interview_location
            )

        updated = entity.update(
            {
                'interview_schedule': dto.interview_schedule,
                'interview_mode': next_mode,
                'interview_location': next_location,
                'updated_by': actor_id,
            },
        )
        try:
            saved = await self._cv_repo.update(updated)
        except Exception as error:
            return Err(error)

        if saved is None:
            return Err(CvNotFoundError(cv_id))
        return Ok(saved)