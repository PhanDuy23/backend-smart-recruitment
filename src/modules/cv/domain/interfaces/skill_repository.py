from abc import abstractmethod
from collections.abc import Sequence
from uuid import UUID

from modules.cv.domain.entities.skill import Skill
from shared.domain.bases.repository import RepositoryABC


class SkillRepositoryABC(RepositoryABC[Skill]):
    @abstractmethod
    async def get_or_create(
        self,
        name: str,
        skill_type: str,
        canonical: str | None = None,
    ) -> Skill:
        """Return existing skill by (name) or create if not found."""
        ...

    @abstractmethod
    async def get_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, Skill]:
        """Fetch many skills by ids in a single query. Missing ids are absent."""
        ...
