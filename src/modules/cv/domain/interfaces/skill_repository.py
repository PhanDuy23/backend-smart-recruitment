from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.skill import Skill
from shared.domain.bases.repository import RepositoryABC


class SkillRepositoryABC(RepositoryABC[Skill]):
    @abstractmethod
    async def get_or_create(self, tenant_id: UUID, name: str, skill_type: int) -> Skill:
        """Return existing skill by (tenant_id, name) or create if not found."""
        ...
