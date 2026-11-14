from __future__ import annotations

from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.exceptions import CvNotFoundError
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.presentation.dtos.cv_status import UpdateCvStatusRequestDTO


class UpdateCvStatusHandler:
    def __init__(self, cv_repo: CvRepositoryABC) -> None:
        self._cv_repo = cv_repo

    async def handle(
        self,
        cv_id: UUID,
        actor_id: UUID,
        dto: UpdateCvStatusRequestDTO,
    ) -> Result[Cv, Exception]:
        entity = await self._cv_repo.get_by_id(cv_id)
        if entity is None:
            return Err(CvNotFoundError(cv_id))

        updated = entity.update(
            {'status': dto.status, 'updated_by': actor_id},
        )
        try:
            saved = await self._cv_repo.update(updated)
        except Exception as error:
            return Err(error)

        if saved is None:
            return Err(CvNotFoundError(cv_id))
        return Ok(saved)