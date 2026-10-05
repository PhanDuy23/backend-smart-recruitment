from abc import abstractmethod
from typing import Any

from simple_result import Err, Ok, Result

from shared.application.instrumentation import CreationUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler
from shared.domain.bases.entity import Entity
from shared.domain.bases.repository import RepositoryABC


class BaseCreateHandler[TEntity: Entity, TCommand](CommandHandler):
    """Base handler cho use case tạo mới entity.

    Subclass BẮT BUỘC implement:
        - _build_entity(command) -> TEntity   : dựng entity từ command
        - _repository                          : property trả về repository

    Subclass CÓ THỂ override:
        - _create_kwargs(command) -> dict      : kwargs thêm khi gọi repo.create()
                                                 (ví dụ: password cho User)

    Ví dụ:
        class CreateCandidateHandler(BaseCreateHandler[Candidate, CreateCandidateCommand]):
            @property
            def _repository(self): return self._candidate_repo

            def _build_entity(self, command): return Candidate(...)
    """

    def __init__(
        self,
        instrumentation: CreationUseCaseInstrumentation[TEntity] | None = None,
    ) -> None:
        self._instrumentation = instrumentation or CreationUseCaseInstrumentation()

    @property
    @abstractmethod
    def _repository(self) -> RepositoryABC[TEntity]: ...

    @abstractmethod
    def _build_entity(self, command: TCommand) -> TEntity: ...

    def _create_kwargs(self, command: TCommand) -> dict[str, Any]:
        """Kwargs bổ sung truyền vào repo.create(). Mặc định rỗng."""
        return {}

    async def handle(self, command: TCommand) -> Result[TEntity, Exception]:
        entity = self._build_entity(command)
        self._instrumentation.before(entity)

        try:
            created = await self._repository.create(entity, **self._create_kwargs(command))
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        self._instrumentation.after(created)
        return Ok(created)
