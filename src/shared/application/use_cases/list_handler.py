from abc import abstractmethod

from pydantic import BaseModel, ConfigDict
from simple_result import Err, Ok, Result

from shared.application.instrumentation import ListingUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler
from shared.domain.bases.collection import Collection
from shared.domain.bases.entity import Entity
from shared.domain.bases.repository import RepositoryABC
from shared.helpers.odata_helper import ODataHelper


class ListCommand(BaseModel):
    """Command chuẩn cho use case lấy danh sách entity có hỗ trợ OData."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    odata: ODataHelper


class BaseListHandler[TEntity: Entity, TCollection: Collection](CommandHandler):
    """Base handler cho use case lấy danh sách entity.

    Cung cấp hai method:
        - handle()            : lấy danh sách, total_stored = số item trả về
        - handle_with_count() : lấy danh sách + đếm tổng số bản ghi trong DB

    Subclass BẮT BUỘC implement:
        - _repository                          : property trả về repository
        - _build_collection(items, total)      : dựng collection từ list entity

    Ví dụ:
        class ListCandidatesHandler(BaseListHandler[Candidate, CandidateCollection]):
            @property
            def _repository(self): return self._candidate_repo

            def _build_collection(self, items, total):
                return CandidateCollection(items, total)
    """

    def __init__(
        self,
        instrumentation: ListingUseCaseInstrumentation[TEntity] | None = None,
    ) -> None:
        self._instrumentation = instrumentation or ListingUseCaseInstrumentation()

    @property
    @abstractmethod
    def _repository(self) -> RepositoryABC[TEntity]: ...

    @abstractmethod
    def _build_collection(
        self, items: list[TEntity], total: int
    ) -> TCollection: ...

    async def handle(self, command: ListCommand) -> Result[TCollection, Exception]:
        self._instrumentation.before()

        try:
            items = await self._repository.all(command.odata.get())
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        self._instrumentation.after(items)
        return Ok(self._build_collection(items, len(items)))

    async def handle_with_count(
        self, command: ListCommand
    ) -> Result[TCollection, Exception]:
        self._instrumentation.before()

        try:
            items = await self._repository.all(command.odata.get())
            total = await self._repository.count(command.odata.get_for_counting())
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        self._instrumentation.after(items)
        return Ok(self._build_collection(items, total))
