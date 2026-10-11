from datetime import UTC, datetime
from uuid import UUID

from modules.cv.domain.entities.project import Project
from modules.cv.domain.interfaces.project_repository import ProjectRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.project import ProjectModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLProjectRepository(
    SQLActiveRepository[Project, ProjectModel], ProjectRepositoryABC
):
    @property
    def model_class(self) -> type[ProjectModel]:
        return ProjectModel

    def _apply_update(self, model: ProjectModel, entity: Project) -> None:  # type: ignore[override]
        model.name = entity.name
        model.description = entity.description
        model.role = entity.role
        model.start_date = (
            datetime.fromtimestamp(entity.start_date, tz=UTC)
            if entity.start_date
            else None
        )
        model.end_date = (
            datetime.fromtimestamp(entity.end_date, tz=UTC)
            if entity.end_date
            else None
        )
        model.team_size = entity.team_size
        model.responsibilities = entity.responsibilities
        model.achievements = entity.achievements
        model.project_url = entity.project_url
        model.github_url = entity.github_url
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[Project]:
        models = await ProjectModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await ProjectModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
