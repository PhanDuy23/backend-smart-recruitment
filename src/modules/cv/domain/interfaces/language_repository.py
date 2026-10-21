from abc import abstractmethod

from modules.cv.domain.entities.language import Language
from shared.domain.bases.repository import RepositoryABC


class LanguageRepositoryABC(RepositoryABC[Language]):
    @abstractmethod
    async def get_or_create(self, name: str, code: str | None) -> Language:
        """Return existing language by (name) or create if not found."""
        ...
