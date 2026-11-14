from __future__ import annotations

from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.exceptions import CvNotFoundError
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO


class GetCvDetailHandler:
    def __init__(
        self,
        cv_repo: CvRepositoryABC,
        loader: RepositoryCvDetailLoader,
    ) -> None:
        self._cv_repo = cv_repo
        self._loader = loader

    async def handle(self, cv_id: UUID) -> Result[CvDetailDTO, Exception]:
        cv = await self._cv_repo.get_by_id(cv_id)
        if cv is None or cv.is_deleted:
            return Err(CvNotFoundError(cv_id))

        detail = await self._loader.load(cv_id)
        if detail is None:
            return Err(CvNotFoundError(cv_id))
        return Ok(detail)