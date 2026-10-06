from uuid import UUID, uuid4

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import CvLanguage, Language
from modules.cv.domain.enums import Proficiency
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class LanguageModel(BaseModel):
    __tablename__ = 'languages'
    __table_args__ = (
        UniqueConstraint(
            'tenant_id', 'name', name='uq_languages_tenant_id_name'
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv_languages: Mapped[list['CvLanguageModel']] = relationship(
        'CvLanguageModel',
        back_populates='language',
        lazy='select',
    )

    def to_entity(self) -> Language:
        return Language(
            id=self.id,
            tenant_id=self.tenant_id,
            name=self.name,
            code=self.code,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Language) -> 'LanguageModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            name=entity.name,
            code=entity.code,
        )


class CvLanguageModel(BaseModel):
    __tablename__ = 'cv_languages'
    __table_args__ = (
        UniqueConstraint(
            'cv_id', 'language_id', name='uq_cv_languages_cv_id_language_id'
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False
    )
    language_id: Mapped[UUID] = mapped_column(
        ForeignKey('languages.id', ondelete='RESTRICT'), nullable=False
    )
    proficiency: Mapped[Proficiency | None] = mapped_column(
        Enum(Proficiency), nullable=True
    )
    certificate: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='cv_languages',
        lazy='select',
    )
    language: Mapped['LanguageModel'] = relationship(
        'LanguageModel',
        back_populates='cv_languages',
        lazy='select',
    )

    def to_entity(self) -> CvLanguage:
        return CvLanguage(
            id=self.id,
            tenant_id=self.tenant_id,
            cv_id=self.cv_id,
            language_id=self.language_id,
            proficiency=self.proficiency,
            certificate=self.certificate,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: CvLanguage) -> 'CvLanguageModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            cv_id=entity.cv_id,
            language_id=entity.language_id,
            proficiency=entity.proficiency,
            certificate=entity.certificate,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
