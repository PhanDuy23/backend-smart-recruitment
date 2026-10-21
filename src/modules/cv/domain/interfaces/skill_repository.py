from abc import abstractmethod

from modules.cv.domain.entities.skill import Skill
from shared.domain.bases.repository import RepositoryABC


class SkillRepositoryABC(RepositoryABC[Skill]):
    @abstractmethod
    async def get_or_create(self, name: str, skill_type: int) -> Skill:
        """Return existing skill by (name) or create if not found."""
        ...
