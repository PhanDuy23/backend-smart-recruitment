from abc import abstractmethod
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from odata_v4_query import ODataQueryOptions
from pydantic import BaseModel

from shared.domain.bases.entity import Entity
from shared.domain.bases.repository import RepositoryABC


class MockRepository[TEntity: Entity, TMockModel: BaseModel](RepositoryABC[TEntity]):
    """Implementation repository in-memory dùng cho testing.

    Tham số kiểu:
        TEntity:    Kiểu entity domain.
        TMockModel: Kiểu Pydantic mock model lưu trong bộ nhớ (tương ứng ORM model).

    Subclass BẮT BUỘC implement:
        - _to_mock_model(entity, **kwargs) -> TMockModel
            Chuyển đổi domain entity (và dữ liệu bổ sung nếu có) thành mock model
            được lưu trong dict in-memory.

    Phương thức all() mặc định hỗ trợ .skip và .top từ ODataQueryOptions.
    Subclass có thể override để thêm lọc theo field khác nếu cần.

    Ví dụ:
        class MockCandidateRepository(
            MockRepository[Candidate, MockCandidateModel]
        ):
            def _to_mock_model(
                self, entity: Candidate, **kwargs: Any
            ) -> MockCandidateModel:
                return MockCandidateModel.from_entity(entity)
    """

    def __init__(self) -> None:
        # Bộ nhớ trong, key là UUID của entity
        self._storage: dict[UUID, TMockModel] = {}

    # ------------------------------------------------------------------
    # Phương thức abstract — subclass phải implement
    # ------------------------------------------------------------------

    @abstractmethod
    def _to_mock_model(self, entity: TEntity, **kwargs: Any) -> TMockModel:
        """Chuyển đổi domain entity thành mock model lưu trong bộ nhớ."""
        ...

    # ------------------------------------------------------------------
    # Triển khai RepositoryABC
    # ------------------------------------------------------------------

    async def get_by_id(self, id_: UUID) -> TEntity | None:
        """Tìm entity theo khóa chính. Trả về None nếu không tìm thấy."""
        model = self._storage.get(id_)
        return model.to_entity() if model else None  # type: ignore[union-attr]

    async def get_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, TEntity]:
        """Lấy nhiều entity theo danh sách khóa chính. Trả về dict id -> entity."""
        return {
            id_: model.to_entity()  # type: ignore[union-attr]
            for id_, model in self._storage.items()
            if id_ in set(ids)
        }

    async def all(self, odata_options: ODataQueryOptions) -> list[TEntity]:
        """Lấy danh sách entity có hỗ trợ skip/top từ OData."""
        items = list(self._storage.values())

        if odata_options.skip:
            items = items[odata_options.skip:]
        if odata_options.top:
            items = items[: odata_options.top]

        return [model.to_entity() for model in items]  # type: ignore[union-attr]

    async def create(self, entity: TEntity, **kwargs: Any) -> TEntity:
        """Lưu entity mới vào bộ nhớ."""
        model = self._to_mock_model(entity, **kwargs)
        self._storage[entity.id] = model
        return model.to_entity()  # type: ignore[union-attr]

    async def update(self, entity: TEntity, **kwargs: Any) -> TEntity | None:
        """Cập nhật entity trong bộ nhớ. Trả về None nếu không tìm thấy."""
        if entity.id not in self._storage:
            return None
        model = self._to_mock_model(entity, **kwargs)
        self._storage[entity.id] = model
        return model.to_entity()  # type: ignore[union-attr]

    async def delete(self, id_: UUID) -> None:
        """Xóa entity khỏi bộ nhớ. Không làm gì nếu không tìm thấy."""
        self._storage.pop(id_, None)

    async def count(self, _: ODataQueryOptions | None = None) -> int:
        """Đếm tổng số bản ghi trong bộ nhớ."""
        return len(self._storage)

    # ------------------------------------------------------------------
    # Tiện ích hỗ trợ testing
    # ------------------------------------------------------------------

    def clear(self) -> None:
        """Xóa toàn bộ dữ liệu — dùng trong teardown của test."""
        self._storage.clear()

    def seed(self, entity: TEntity, **kwargs: Any) -> TEntity:
        """Chèn bản ghi trực tiếp vào bộ nhớ mà không qua create().

        Dùng để khởi tạo fixture test một cách đồng bộ.
        """
        model = self._to_mock_model(entity, **kwargs)
        self._storage[entity.id] = model
        return model.to_entity()  # type: ignore[union-attr]

    def all_raw(self) -> list[TMockModel]:
        """Trả về toàn bộ mock model thô — dùng để kiểm tra trạng thái nội bộ trong test."""
        return list(self._storage.values())
