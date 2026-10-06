"""Mock in-memory repository cho Candidate — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockCandidateModel(BaseModel):
    """Lightweight in-memory representation của Candidate."""

    id: UUID
    tenant_id: UUID
    full_name: str
    email: str | None = None
    phone_number: str | None = None
    address: str | None = None
    date_of_birth: float | None = None
    gender: str | None = None
    linked_in_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    deleted_at: float | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Candidate:
        return Candidate(
            id=self.id,
            tenant_id=self.tenant_id,
            full_name=self.full_name,
            email=self.email,
            phone_number=self.phone_number,
            address=self.address,
            date_of_birth=self.date_of_birth,
            gender=self.gender,  # type: ignore[arg-type]
            linked_in_url=self.linked_in_url,
            github_url=self.github_url,
            portfolio_url=self.portfolio_url,
            created_by=self.created_by,
            updated_by=self.updated_by,
            deleted_at=self.deleted_at,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: Candidate) -> '_MockCandidateModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            full_name=entity.full_name,
            email=entity.email,
            phone_number=entity.phone_number,
            address=entity.address,
            date_of_birth=entity.date_of_birth,
            gender=entity.gender.value if entity.gender else None,
            linked_in_url=entity.linked_in_url,
            github_url=entity.github_url,
            portfolio_url=entity.portfolio_url,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            deleted_at=entity.deleted_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class MockCandidateRepository(
    MockRepository[Candidate, _MockCandidateModel], CandidateRepositoryABC
):
    def _to_mock_model(self, entity: Candidate, **_kwargs: Any) -> _MockCandidateModel:
        return _MockCandidateModel.from_entity(entity)

    async def get_by_tenant_and_email(
        self, tenant_id: UUID, email: str
    ) -> Candidate | None:
        for m in self._storage.values():
            if m.tenant_id == tenant_id and m.email == email:
                return m.to_entity()
        return None

    async def get_by_tenant_and_phone(
        self, tenant_id: UUID, phone_number: str
    ) -> Candidate | None:
        for m in self._storage.values():
            if m.tenant_id == tenant_id and m.phone_number == phone_number:
                return m.to_entity()
        return None
