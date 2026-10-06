from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.language import Language
from shared.domain.bases.repository import RepositoryABC


class LanguageRepositoryABC(RepositoryABC[Language]):
    @abstractmethod
    async def get_or_create(self, tenant_id: UUID, name: str, code: str | None) -> Language:
        """Return existing language by (tenant_id, name) or create if not found."""
        ...
