from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import CvSkill, Skill
from modules.cv.domain.enums import SkillType
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class SkillModel(BaseModel):
    __tablename__ = 'skills'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'name', name='uq_skills_tenant_id_name'),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    skill_type: Mapped[SkillType] = mapped_column(Enum(SkillType), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv_skills: Mapped[list['CvSkillModel']] = relationship(
        'CvSkillModel',
        back_populates='skill',
        lazy='select',
    )

    def to_entity(self) -> Skill:
        return Skill(
            id=self.id,
            tenant_id=self.tenant_id,
            skill_type=self.skill_type,
            name=self.name,
            description=self.description,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Skill) -> 'SkillModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            skill_type=entity.skill_type,
            name=entity.name,
            description=entity.description,
        )


class CvSkillModel(BaseModel):
    __tablename__ = 'cv_skills'
    __table_args__ = (
        UniqueConstraint('cv_id', 'skill_id', name='uq_cv_skills_cv_id_skill_id'),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False
    )
    skill_id: Mapped[UUID] = mapped_column(
        ForeignKey('skills.id', ondelete='RESTRICT'), nullable=False
    )
    years_of_experience: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='cv_skills',
        lazy='select',
    )
    skill: Mapped['SkillModel'] = relationship(
        'SkillModel',
        back_populates='cv_skills',
        lazy='select',
    )

    def to_entity(self) -> CvSkill:
        return CvSkill(
            id=self.id,
            tenant_id=self.tenant_id,
            cv_id=self.cv_id,
            skill_id=self.skill_id,
            years_of_experience=self.years_of_experience,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: CvSkill) -> 'CvSkillModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            cv_id=entity.cv_id,
            skill_id=entity.skill_id,
            years_of_experience=entity.years_of_experience,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
