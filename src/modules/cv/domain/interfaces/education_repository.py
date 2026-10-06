from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.education import Education
from shared.domain.bases.repository import RepositoryABC


class EducationRepositoryABC(RepositoryABC[Education]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[Education]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
