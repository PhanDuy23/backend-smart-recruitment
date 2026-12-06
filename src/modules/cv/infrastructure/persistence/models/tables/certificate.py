from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Certificate
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class CertificateModel(BaseModel):
    __tablename__ = 'certificates'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    issuing_organization: Mapped[str | None] = mapped_column(String(255), nullable=True)
    issue_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expiration_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    credential_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    credential_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    credibility_tier: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='certificates',
        lazy='select',
    )

    def to_entity(self) -> Certificate:
        return Certificate(
            id=self.id,
            cv_id=self.cv_id,
            name=self.name,
            issuing_organization=self.issuing_organization,
            issue_date=self.issue_date.timestamp() if self.issue_date else None,
            expiration_date=(
                self.expiration_date.timestamp() if self.expiration_date else None
            ),
            credential_id=self.credential_id,
            credential_url=self.credential_url,
            description=self.description,
            credibility_tier=self.credibility_tier,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Certificate) -> 'CertificateModel':
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            name=entity.name,
            issuing_organization=entity.issuing_organization,
            issue_date=(
                datetime.fromtimestamp(max(entity.issue_date, 0.0), tz=UTC)
                if entity.issue_date else None
            ),
            expiration_date=(
                datetime.fromtimestamp(max(entity.expiration_date, 0.0), tz=UTC)
                if entity.expiration_date else None
            ),
            credential_id=entity.credential_id,
            credential_url=entity.credential_url,
            description=entity.description,
            credibility_tier=entity.credibility_tier,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
