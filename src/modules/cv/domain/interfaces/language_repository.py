from abc import abstractmethod
from collections.abc import Sequence
from uuid import UUID

from modules.cv.domain.entities.language import Language
from shared.domain.bases.repository import RepositoryABC


class LanguageRepositoryABC(RepositoryABC[Language]):
    @abstractmethod
    async def get_or_create(self, name: str, code: str | None) -> Language:
        """Return existing language by (name) or create if not found."""
        ...

    @abstractmethod
    async def get_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, Language]:
        """Fetch many languages by ids in a single query. Missing ids are absent."""
        ...
