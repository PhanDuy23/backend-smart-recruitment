from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import Field

from shared.domain.bases.entity import Entity


class Education(Entity):
    cv_id: UUID

    institution: str | None = Field(default=None, min_length=1, max_length=255)
    degree: str | None = Field(default=None, max_length=255)
    field_of_study: str | None = Field(default=None, max_length=255)

    start_date: float | None = None  # Unix timestamp (date precision)
    end_date: float | None = None  # Unix timestamp (date precision)
    gpa: Decimal | None = None
    description: str | None = None

    # ── cv_structured v2 fields (Python-computed) ─────────────────────────────
    is_tech_major: bool = False
    gpa_scale: float | None = None

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()

            self._cv_id = None
            self._institution = None
            self._degree = None
            self._field_of_study = None
            self._start_date = None
            self._end_date = None
            self._gpa = None
            self._description = None
            self._is_tech_major = False
            self._gpa_scale = None
            self._created_by = None
            self._updated_by = None

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_institution(self, institution: str | None) -> Self:
            self._institution = institution
            return self

        def with_degree(self, degree: str | None) -> Self:
            self._degree = degree
            return self

        def with_field_of_study(self, field_of_study: str | None) -> Self:
            self._field_of_study = field_of_study
            return self

        def with_start_date(self, start_date: float | None) -> Self:
            self._start_date = start_date
            return self

        def with_end_date(self, end_date: float | None) -> Self:
            self._end_date = end_date
            return self

        def with_gpa(self, gpa: Decimal | None) -> Self:
            self._gpa = gpa
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def with_is_tech_major(self, is_tech_major: bool) -> Self:
            self._is_tech_major = is_tech_major
            return self

        def with_gpa_scale(self, gpa_scale: float | None) -> Self:
            self._gpa_scale = gpa_scale
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'Education':
            return Education.model_validate(
                {
                    'id': self._id,
                    'cv_id': self._cv_id,
                    'institution': self._institution,
                    'degree': self._degree,
                    'field_of_study': self._field_of_study,
                    'start_date': self._start_date,
                    'end_date': self._end_date,
                    'gpa': self._gpa,
                    'description': self._description,
                    'is_tech_major': self._is_tech_major,
                    'gpa_scale': self._gpa_scale,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
