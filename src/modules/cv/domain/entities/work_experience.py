from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import EmploymentType
from shared.domain.bases.entity import Entity


class WorkExperience(Entity):
    tenant_id: UUID
    cv_id: UUID

    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    position: str | None = Field(default=None, min_length=1, max_length=255)
    employment_type: EmploymentType | None = None
    location: str | None = Field(default=None, max_length=255)

    start_date: float | None = None  # Unix timestamp (date precision)
    end_date: float | None = None  # Unix timestamp (date precision)
    is_current: bool = False

    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._cv_id = None
            self._company_name = None
            self._position = None
            self._employment_type = None
            self._location = None
            self._start_date = None
            self._end_date = None
            self._is_current = False
            self._description = None
            self._responsibilities = None
            self._achievements = None
            self._created_by = None
            self._updated_by = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_company_name(self, company_name: str | None) -> Self:
            self._company_name = company_name
            return self

        def with_position(self, position: str | None) -> Self:
            self._position = position
            return self

        def with_employment_type(
            self, employment_type: EmploymentType | str | None
        ) -> Self:
            self._employment_type = employment_type
            return self

        def with_location(self, location: str | None) -> Self:
            self._location = location
            return self

        def with_start_date(self, start_date: float | None) -> Self:
            self._start_date = start_date
            return self

        def with_end_date(self, end_date: float | None) -> Self:
            self._end_date = end_date
            return self

        def with_is_current(self, is_current: bool) -> Self:
            self._is_current = is_current
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def with_responsibilities(self, responsibilities: str | None) -> Self:
            self._responsibilities = responsibilities
            return self

        def with_achievements(self, achievements: str | None) -> Self:
            self._achievements = achievements
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'WorkExperience':
            return WorkExperience.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'cv_id': self._cv_id,
                    'company_name': self._company_name,
                    'position': self._position,
                    'employment_type': self._employment_type,
                    'location': self._location,
                    'start_date': self._start_date,
                    'end_date': self._end_date,
                    'is_current': self._is_current,
                    'description': self._description,
                    'responsibilities': self._responsibilities,
                    'achievements': self._achievements,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
