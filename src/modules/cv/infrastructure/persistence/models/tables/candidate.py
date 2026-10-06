from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Text
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Candidate
from modules.cv.domain.enums import Gender
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class CandidateModel(BaseModel):
    __tablename__ = 'candidates'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_of_birth: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    gender: Mapped[Gender | None] = mapped_column(
        ENUM(Gender, create_type=False), nullable=True
    )
    linked_in_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    github_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    portfolio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    cvs: Mapped[list['CvModel']] = relationship(  # noqa: F821
        'CvModel',
        back_populates='candidate',
        lazy='selectin',
        cascade='all, delete-orphan',
    )

    def to_entity(self) -> Candidate:
        return Candidate(
            id=self.id,
            tenant_id=self.tenant_id,
            full_name=self.full_name,
            email=self.email,
            phone_number=self.phone_number,
            address=self.address,
            date_of_birth=(
                self.date_of_birth.timestamp() if self.date_of_birth else None
            ),
            gender=self.gender,
            linked_in_url=self.linked_in_url,
            github_url=self.github_url,
            portfolio_url=self.portfolio_url,
            created_by=self.created_by,
            updated_by=self.updated_by,
            deleted_at=self.deleted_at.timestamp() if self.deleted_at else None,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Candidate) -> 'CandidateModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            full_name=entity.full_name,
            email=entity.email,
            phone_number=entity.phone_number,
            address=entity.address,
            date_of_birth=(
                datetime.fromtimestamp(entity.date_of_birth, tz=UTC)
                if entity.date_of_birth
                else None
            ),
            gender=entity.gender,
            linked_in_url=entity.linked_in_url,
            github_url=entity.github_url,
            portfolio_url=entity.portfolio_url,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            deleted_at=(
                datetime.fromtimestamp(entity.deleted_at, tz=UTC)
                if entity.deleted_at
                else None
            ),
        )
