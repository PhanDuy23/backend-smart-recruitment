from uuid import UUID

from modules.cv.domain.entities.language import Language
from modules.cv.domain.interfaces.language_repository import LanguageRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.language import LanguageModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLLanguageRepository(
    SQLActiveRepository[Language, LanguageModel], LanguageRepositoryABC
):
    @property
    def model_class(self) -> type[LanguageModel]:
        return LanguageModel

    def _apply_update(self, model: LanguageModel, entity: Language) -> None:  # type: ignore[override]
        model.name = entity.name
        model.code = entity.code

    async def get_or_create(
        self, tenant_id: UUID, name: str, code: str | None
    ) -> Language:
        existing = await LanguageModel.filter(tenant_id=tenant_id, name=name).all()
        if existing:
            return existing[0].to_entity()

        lang = (
            Language.Builder()
            .with_tenant_id(tenant_id)
            .with_name(name)
            .with_code(code)
            .build()
        )
        return await self.create(lang)
