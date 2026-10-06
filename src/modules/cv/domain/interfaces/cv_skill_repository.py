from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.cv_skill import CvSkill
from shared.domain.bases.repository import RepositoryABC


class CvSkillRepositoryABC(RepositoryABC[CvSkill]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[CvSkill]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
