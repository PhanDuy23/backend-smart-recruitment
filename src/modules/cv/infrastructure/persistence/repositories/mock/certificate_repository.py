"""Mock in-memory repository cho Certificate — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.certificate import Certificate
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockCertificateModel(BaseModel):
    id: UUID
    cv_id: UUID
    name: str | None
    issuing_organization: str | None = None
    issue_date: float | None = None
    expiration_date: float | None = None
    credential_id: str | None = None
    credential_url: str | None = None
    description: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Certificate:
        return Certificate(
            id=self.id,
            cv_id=self.cv_id,
            name=self.name,
            issuing_organization=self.issuing_organization,
            issue_date=self.issue_date,
            expiration_date=self.expiration_date,
            credential_id=self.credential_id,
            credential_url=self.credential_url,
            description=self.description,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: Certificate) -> '_MockCertificateModel':
        return cls(
            id=e.id,
            cv_id=e.cv_id,
            name=e.name,
            issuing_organization=e.issuing_organization,
            issue_date=e.issue_date,
            expiration_date=e.expiration_date,
            credential_id=e.credential_id,
            credential_url=e.credential_url,
            description=e.description,
            created_by=e.created_by,
            updated_by=e.updated_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class MockCertificateRepository(
    MockRepository[Certificate, _MockCertificateModel], CertificateRepositoryABC
):
    def _to_mock_model(
        self, entity: Certificate, **_kwargs: Any
    ) -> _MockCertificateModel:
        return _MockCertificateModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[Certificate]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
