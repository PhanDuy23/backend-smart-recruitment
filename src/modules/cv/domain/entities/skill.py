from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import SkillType
from shared.domain.bases.entity import Entity


class Skill(Entity):
    tenant_id: UUID
    skill_type: SkillType
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._skill_type = None
            self._name = None
            self._description = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_skill_type(self, skill_type: SkillType | int) -> Self:
            self._skill_type = skill_type
            return self

        def with_name(self, name: str) -> Self:
            self._name = name
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def build(self) -> 'Skill':
            return Skill.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'skill_type': self._skill_type,
                    'name': self._name,
                    'description': self._description,
                }
            )
