from datetime import UTC, datetime
from uuid import UUID

from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from shared.infrastructure.persistence.repositories.sqlactive import (
    SQLActiveRepository,
)


class SQLCandidateRepository(
    SQLActiveRepository[Candidate, CandidateModel], CandidateRepositoryABC
):
    @property
    def model_class(self) -> type[CandidateModel]:
        return CandidateModel

    def _apply_update(self, model: CandidateModel, entity: Candidate) -> None:  # type: ignore[override]
        model.full_name = entity.full_name
        model.email = entity.email
        model.phone_number = entity.phone_number
        model.address = entity.address
        model.date_of_birth = (
            datetime.fromtimestamp(entity.date_of_birth, tz=UTC)
            if entity.date_of_birth is not None else None
        )
        model.gender = entity.gender
        model.linked_in_url = entity.linked_in_url
        model.github_url = entity.github_url
        model.portfolio_url = entity.portfolio_url

    async def get_by_tenant_and_email(
        self, tenant_id: UUID, email: str
    ) -> Candidate | None:
        model = await CandidateModel.filter(tenant_id=tenant_id, email=email).all()
        if not model:
            return None
        return model[0].to_entity()

    async def get_by_tenant_and_phone(
        self, tenant_id: UUID, phone_number: str
    ) -> Candidate | None:
        model = await CandidateModel.filter(
            tenant_id=tenant_id, phone_number=phone_number
        ).all()
        if not model:
            return None
        return model[0].to_entity()
