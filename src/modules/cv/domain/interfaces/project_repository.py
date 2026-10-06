from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.project import Project
from shared.domain.bases.repository import RepositoryABC


class ProjectRepositoryABC(RepositoryABC[Project]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[Project]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
