from uuid import UUID

from structlog.stdlib import BoundLogger

from shared.domain.bases.entity import Entity
from shared.domain.bases.error import Error


class UseCaseInstrumentation:
    def __init__(self, logger: BoundLogger | None = None) -> None:
        if logger:
            self._logger: BoundLogger = logger

    def set_logger(self, logger: BoundLogger) -> None:
        self._logger = logger

    @property
    def _has_logger(self) -> bool:
        return hasattr(self, '_logger')

    def before(self, *args, **kwargs) -> None:
        pass

    def after(self, *args, **kwargs) -> None:
        pass

    def error(self, error: Exception) -> None:
        if self._has_logger:
            self._logger.exception('Unexpected error in use case', error=str(error))

    def validation_error(self, error: Error) -> None:
        if self._has_logger:
            self._logger.warning('Validation error in use case', code=error.code, detail=error.detail)

    def not_found(self, *args, **kwargs) -> None:
        pass


class CreationUseCaseInstrumentation[T: Entity](UseCaseInstrumentation):
    def before(self, entity: T) -> None:
        if self._has_logger:
            self._logger.debug('Creating entity', entity_id=str(entity.id))

    def after(self, entity: T) -> None:
        if self._has_logger:
            self._logger.info('Entity created', entity_id=str(entity.id))


class DeletionUseCaseInstrumentation(UseCaseInstrumentation):
    def before(self, id_: UUID) -> None:
        if self._has_logger:
            self._logger.debug('Deleting entity', entity_id=str(id_))

    def after(self, id_: UUID) -> None:
        if self._has_logger:
            self._logger.info('Entity deleted', entity_id=str(id_))


class RetrievalUseCaseInstrumentation[T: Entity](UseCaseInstrumentation):
    def before(self, id_: UUID) -> None:
        if self._has_logger:
            self._logger.debug('Retrieving entity', entity_id=str(id_))

    def after(self, entity: T) -> None:
        if self._has_logger:
            self._logger.debug('Entity retrieved', entity_id=str(entity.id))

    def not_found(self, id_: UUID) -> None:
        if self._has_logger:
            self._logger.warning('Entity not found', entity_id=str(id_))


class ListingUseCaseInstrumentation[T: Entity](UseCaseInstrumentation):
    def before(self) -> None:
        if self._has_logger:
            self._logger.debug('Listing entities')

    def after(self, entities: list[T]) -> None:
        if self._has_logger:
            self._logger.debug('Entities listed', count=len(entities))


class UpdateUseCaseInstrumentation[T: Entity](UseCaseInstrumentation):
    def before(self, entity: T) -> None:
        if self._has_logger:
            self._logger.debug('Updating entity', entity_id=str(entity.id))

    def after(self, entity: T, created: bool = False) -> None:
        if self._has_logger:
            action = 'created' if created else 'updated'
            self._logger.info(f'Entity {action}', entity_id=str(entity.id))

    def not_found(self, id_: UUID) -> None:
        if self._has_logger:
            self._logger.warning('Entity not found for update', entity_id=str(id_))
