from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.cv_language import CvLanguage
from shared.domain.bases.repository import RepositoryABC


class CvLanguageRepositoryABC(RepositoryABC[CvLanguage]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[CvLanguage]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
