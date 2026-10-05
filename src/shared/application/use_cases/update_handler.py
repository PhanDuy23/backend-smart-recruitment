from abc import abstractmethod
from typing import Any
from uuid import UUID

from simple_result import Err, Ok, Result

from shared.application.instrumentation import UpdateUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler
from shared.domain.bases.entity import Entity
from shared.domain.bases.error import Error
from shared.domain.bases.repository import RepositoryABC


class BaseUpdateHandler[TEntity: Entity, TCommand, TPartialCommand](CommandHandler):
    """Base handler cho use case cập nhật entity.

    Cung cấp hai method:
        - handle(command)         : full update — dựng entity mới từ command rồi update
        - handle_partial(command) : patch update — fetch entity → apply diff → update

    Subclass BẮT BUỘC implement:
        - _repository
        - _not_found_error(id_) -> Error
        - _build_entity(command) -> TEntity   (dùng cho handle)

    Subclass CÓ THỂ override:
        - _update_kwargs(command) -> dict     : kwargs bổ sung cho repo.update()

    Ví dụ:
        class UpdateCandidateHandler(
            BaseUpdateHandler[Candidate, UpdateCandidateCommand, PartialUpdateCandidateCommand]
        ):
            @property
            def _repository(self): return self._candidate_repo

            def _not_found_error(self, id_): return CandidateNotFoundError(id_)

            def _build_entity(self, command): return Candidate(id=command.id, ...)
    """

    def __init__(
        self,
        instrumentation: UpdateUseCaseInstrumentation[TEntity] | None = None,
    ) -> None:
        self._instrumentation = instrumentation or UpdateUseCaseInstrumentation()

    @property
    @abstractmethod
    def _repository(self) -> RepositoryABC[TEntity]: ...

    @abstractmethod
    def _not_found_error(self, id_: UUID) -> Error: ...

    @abstractmethod
    def _build_entity(self, command: TCommand) -> TEntity: ...

    def _update_kwargs(self, command: TCommand | TPartialCommand) -> dict[str, Any]:
        """Kwargs bổ sung truyền vào repo.update(). Mặc định rỗng."""
        return {}

    async def handle(self, command: TCommand) -> Result[TEntity, Exception]:
        entity = self._build_entity(command)
        self._instrumentation.before(entity)

        try:
            updated = await self._repository.update(entity, **self._update_kwargs(command))
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        if not updated:
            self._instrumentation.not_found(entity.id)
            return Err(self._not_found_error(entity.id))

        self._instrumentation.after(updated)
        return Ok(updated)

    async def handle_partial(
        self, command: TPartialCommand
    ) -> Result[TEntity, Exception]:
        id_: UUID = command.id  # type: ignore[attr-defined]
        entity = await self._repository.get_by_id(id_)

        if not entity:
            self._instrumentation.not_found(id_)
            return Err(self._not_found_error(id_))

        self._instrumentation.before(entity)
        entity = entity.update(command)

        try:
            updated = await self._repository.update(entity, **self._update_kwargs(command))
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        if not updated:
            self._instrumentation.not_found(entity.id)
            return Err(self._not_found_error(entity.id))

        self._instrumentation.after(updated)
        return Ok(updated)
