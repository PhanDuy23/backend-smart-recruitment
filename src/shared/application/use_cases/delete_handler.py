from abc import abstractmethod
from uuid import UUID

from pydantic import BaseModel
from simple_result import Err, Ok, Result

from shared.application.instrumentation import DeletionUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler
from shared.domain.bases.repository import RepositoryABC
from shared.domain.bases.entity import Entity


class DeleteCommand(BaseModel):
    """Command chuẩn cho use case xóa entity theo id."""
    id: UUID


class BaseDeleteHandler[TEntity: Entity](CommandHandler):
    """Base handler cho use case xóa entity.

    Subclass BẮT BUỘC implement:
        - _repository : property trả về repository

    Ví dụ:
        class DeleteCandidateHandler(BaseDeleteHandler[Candidate]):
            @property
            def _repository(self): return self._candidate_repo
    """

    def __init__(
        self,
        instrumentation: DeletionUseCaseInstrumentation | None = None,
    ) -> None:
        self._instrumentation = instrumentation or DeletionUseCaseInstrumentation()

    @property
    @abstractmethod
    def _repository(self) -> RepositoryABC[TEntity]: ...

    async def handle(self, command: DeleteCommand) -> Result[None, Exception]:
        self._instrumentation.before(command.id)

        try:
            await self._repository.delete(command.id)
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        self._instrumentation.after(command.id)
        return Ok(None)
