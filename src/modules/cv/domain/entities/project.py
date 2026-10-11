from typing import Self
from uuid import UUID

from pydantic import Field

from shared.domain.bases.entity import Entity


class Project(Entity):
    tenant_id: UUID
    cv_id: UUID

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    role: str | None = Field(default=None, max_length=255)

    start_date: float | None = None  # Unix timestamp (date precision)
    end_date: float | None = None  # Unix timestamp (date precision)
    team_size: int | None = None

    responsibilities: str | None = None
    achievements: str | None = None

    project_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._cv_id = None
            self._name = None
            self._description = None
            self._role = None
            self._start_date = None
            self._end_date = None
            self._team_size = None
            self._responsibilities = None
            self._achievements = None
            self._project_url = None
            self._github_url = None
            self._created_by = None
            self._updated_by = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_name(self, name: str | None) -> Self:
            self._name = name
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def with_role(self, role: str | None) -> Self:
            self._role = role
            return self

        def with_start_date(self, start_date: float | None) -> Self:
            self._start_date = start_date
            return self

        def with_end_date(self, end_date: float | None) -> Self:
            self._end_date = end_date
            return self

        def with_team_size(self, team_size: int | None) -> Self:
            self._team_size = team_size
            return self

        def with_responsibilities(self, responsibilities: str | None) -> Self:
            self._responsibilities = responsibilities
            return self

        def with_achievements(self, achievements: str | None) -> Self:
            self._achievements = achievements
            return self

        def with_project_url(self, project_url: str | None) -> Self:
            self._project_url = project_url
            return self

        def with_github_url(self, github_url: str | None) -> Self:
            self._github_url = github_url
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'Project':
            return Project.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'cv_id': self._cv_id,
                    'name': self._name,
                    'description': self._description,
                    'role': self._role,
                    'start_date': self._start_date,
                    'end_date': self._end_date,
                    'team_size': self._team_size,
                    'responsibilities': self._responsibilities,
                    'achievements': self._achievements,
                    'project_url': self._project_url,
                    'github_url': self._github_url,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
