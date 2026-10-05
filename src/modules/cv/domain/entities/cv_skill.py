from decimal import Decimal
from typing import Self
from uuid import UUID

from shared.domain.bases.entity import Entity


class CvSkill(Entity):
    tenant_id: UUID
    cv_id: UUID
    skill_id: UUID
    years_of_experience: Decimal | None = None

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._cv_id = None
            self._skill_id = None
            self._years_of_experience = None
            self._created_by = None
            self._updated_by = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_skill_id(self, skill_id: UUID) -> Self:
            self._skill_id = skill_id
            return self

        def with_years_of_experience(
            self, years_of_experience: Decimal | None
        ) -> Self:
            self._years_of_experience = years_of_experience
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'CvSkill':
            return CvSkill.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'cv_id': self._cv_id,
                    'skill_id': self._skill_id,
                    'years_of_experience': self._years_of_experience,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
