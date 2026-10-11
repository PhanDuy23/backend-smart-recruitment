from datetime import UTC, datetime
from uuid import UUID

from modules.cv.domain.entities.certificate import Certificate
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.certificate import (
    CertificateModel,
)
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLCertificateRepository(
    SQLActiveRepository[Certificate, CertificateModel], CertificateRepositoryABC
):
    @property
    def model_class(self) -> type[CertificateModel]:
        return CertificateModel

    def _apply_update(self, model: CertificateModel, entity: Certificate) -> None:  # type: ignore[override]
        model.name = entity.name
        model.issuing_organization = entity.issuing_organization
        model.issue_date = (
            datetime.fromtimestamp(entity.issue_date, tz=UTC)
            if entity.issue_date
            else None
        )
        model.expiration_date = (
            datetime.fromtimestamp(entity.expiration_date, tz=UTC)
            if entity.expiration_date
            else None
        )
        model.credential_id = entity.credential_id
        model.credential_url = entity.credential_url
        model.description = entity.description
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[Certificate]:
        models = await CertificateModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await CertificateModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
