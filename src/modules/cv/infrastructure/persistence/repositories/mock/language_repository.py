"""Mock in-memory repositories cho Language và CvLanguage — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.cv_language import CvLanguage
from modules.cv.domain.entities.language import Language
from modules.cv.domain.enums import Proficiency
from modules.cv.domain.interfaces.cv_language_repository import CvLanguageRepositoryABC
from modules.cv.domain.interfaces.language_repository import LanguageRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository

# ── Language ───────────────────────────────────────────────────────────────────

class _MockLanguageModel(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    code: str | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Language:
        return Language(
            id=self.id, tenant_id=self.tenant_id,
            name=self.name, code=self.code,
            created_at=self.created_at, updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: Language) -> '_MockLanguageModel':
        return cls(
            id=e.id, tenant_id=e.tenant_id,
            name=e.name, code=e.code,
            created_at=e.created_at, updated_at=e.updated_at,
        )


class MockLanguageRepository(
    MockRepository[Language, _MockLanguageModel], LanguageRepositoryABC
):
    def _to_mock_model(self, entity: Language, **_kwargs: Any) -> _MockLanguageModel:
        return _MockLanguageModel.from_entity(entity)

    async def get_or_create(
        self, tenant_id: UUID, name: str, code: str | None
    ) -> Language:
        for m in self._storage.values():
            if m.tenant_id == tenant_id and m.name == name:
                return m.to_entity()
        lang = (
            Language.Builder()
            .with_tenant_id(tenant_id)
            .with_name(name)
            .with_code(code)
            .build()
        )
        return await self.create(lang)


# ── CvLanguage ─────────────────────────────────────────────────────────────────

class _MockCvLanguageModel(BaseModel):
    id: UUID
    tenant_id: UUID
    cv_id: UUID
    language_id: UUID
    proficiency: str | None = None
    certificate: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> CvLanguage:
        return CvLanguage(
            id=self.id, tenant_id=self.tenant_id, cv_id=self.cv_id,
            language_id=self.language_id,
            proficiency=Proficiency(self.proficiency) if self.proficiency else None,
            certificate=self.certificate,
            created_by=self.created_by, updated_by=self.updated_by,
            created_at=self.created_at, updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: CvLanguage) -> '_MockCvLanguageModel':
        return cls(
            id=e.id, tenant_id=e.tenant_id, cv_id=e.cv_id,
            language_id=e.language_id,
            proficiency=e.proficiency.value if e.proficiency else None,
            certificate=e.certificate,
            created_by=e.created_by, updated_by=e.updated_by,
            created_at=e.created_at, updated_at=e.updated_at,
        )


class MockCvLanguageRepository(
    MockRepository[CvLanguage, _MockCvLanguageModel], CvLanguageRepositoryABC
):
    def _to_mock_model(self, entity: CvLanguage, **_kwargs: Any) -> _MockCvLanguageModel:
        return _MockCvLanguageModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[CvLanguage]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
