from uuid import UUID, uuid4

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from modules.cv.domain.entities import CvLevel
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class CvLevelModel(BaseModel):
    __tablename__ = 'cv_levels'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(nullable=False)

    def to_entity(self) -> CvLevel:
        return CvLevel(
            id=self.id,
            name=self.name,
            description=self.description,
            order=self.order,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: CvLevel) -> 'CvLevelModel':
        return cls(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            order=entity.order,
        )
