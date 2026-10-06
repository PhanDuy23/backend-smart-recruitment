from abc import abstractmethod
from uuid import UUID

from modules.cv.domain.entities.certificate import Certificate
from shared.domain.bases.repository import RepositoryABC


class CertificateRepositoryABC(RepositoryABC[Certificate]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[Certificate]: ...

    @abstractmethod
    async def delete_by_cv(self, cv_id: UUID) -> None: ...
