from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import Proficiency
from shared.domain.bases.entity import Entity


class CvLanguage(Entity):
    tenant_id: UUID
    cv_id: UUID
    language_id: UUID

    proficiency: Proficiency | None = None
    certificate: str | None = Field(default=None, max_length=255)

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._cv_id = None
            self._language_id = None
            self._proficiency = None
            self._certificate = None
            self._created_by = None
            self._updated_by = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_language_id(self, language_id: UUID) -> Self:
            self._language_id = language_id
            return self

        def with_proficiency(self, proficiency: Proficiency | str | None) -> Self:
            self._proficiency = proficiency
            return self

        def with_certificate(self, certificate: str | None) -> Self:
            self._certificate = certificate
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'CvLanguage':
            return CvLanguage.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'cv_id': self._cv_id,
                    'language_id': self._language_id,
                    'proficiency': self._proficiency,
                    'certificate': self._certificate,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
