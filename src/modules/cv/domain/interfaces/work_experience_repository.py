from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.work_experience import WorkExperience
from shared.domain.bases.repository import RepositoryABC


class WorkExperienceRepositoryABC(RepositoryABC[WorkExperience]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[WorkExperience]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
