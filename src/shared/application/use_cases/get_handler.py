from abc import abstractmethod
from uuid import UUID

from pydantic import BaseModel
from simple_result import Err, Ok, Result

from shared.application.instrumentation import RetrievalUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler
from shared.domain.bases.entity import Entity
from shared.domain.bases.error import Error
from shared.domain.bases.repository import RepositoryABC


class GetCommand(BaseModel):
    """Command chuẩn cho use case lấy một entity theo id."""
    id: UUID


class BaseGetHandler[TEntity: Entity](CommandHandler):
    """Base handler cho use case lấy một entity theo id.

    Subclass BẮT BUỘC implement:
        - _repository                              : property trả về repository
        - _not_found_error(id_) -> Error           : domain error khi không tìm thấy

    Ví dụ:
        class GetCandidateHandler(BaseGetHandler[Candidate]):
            @property
            def _repository(self): return self._candidate_repo

            def _not_found_error(self, id_): return CandidateNotFoundError(id_)
    """

    def __init__(
        self,
        instrumentation: RetrievalUseCaseInstrumentation[TEntity] | None = None,
    ) -> None:
        self._instrumentation = instrumentation or RetrievalUseCaseInstrumentation()

    @property
    @abstractmethod
    def _repository(self) -> RepositoryABC[TEntity]: ...

    @abstractmethod
    def _not_found_error(self, id_: UUID) -> Error: ...

    async def handle(self, command: GetCommand) -> Result[TEntity, Exception]:
        self._instrumentation.before(command.id)

        try:
            entity = await self._repository.get_by_id(command.id)
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        if not entity:
            self._instrumentation.not_found(command.id)
            return Err(self._not_found_error(command.id))

        self._instrumentation.after(entity)
        return Ok(entity)
