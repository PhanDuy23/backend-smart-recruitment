"""Skill DTOs.

SkillDetailDTO flattens CvSkill + Skill into one object so the
frontend does not need to perform an extra join.
"""

from __future__ import annotations


from modules.cv.domain.entities.cv_skill import CvSkill
from modules.cv.domain.entities.skill import Skill
from shared.presentation.dtos import ResponseDTO


class SkillDetailDTO(ResponseDTO):
    """CvSkill + Skill flattened."""

    cv_skill_id: str
    skill_id: str
    skill_type: str        # 'TECHNICAL' | 'SOFT'
    name: str
    description: str | None
    months_of_experience: int | None

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    canonical: str | None = None

    @classmethod
    def from_entities(cls, cv_skill: CvSkill, skill: Skill) -> SkillDetailDTO:
        return cls(
            cv_skill_id=str(cv_skill.id),
            skill_id=str(skill.id),
            skill_type=skill.skill_type.name,
            name=skill.name,
            description=skill.description,
            months_of_experience=cv_skill.months_of_experience,
            canonical=skill.canonical,
        )
