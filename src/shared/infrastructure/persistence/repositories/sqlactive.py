from abc import abstractmethod
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from odata_v4_query import ODataQueryOptions
from odata_v4_query.utils.sqlalchemy import apply_to_sqlalchemy_query
from sqlactive import DBConnection, execute
from sqlactive.base_model import ActiveRecordBaseModel

from shared.domain.bases.entity import Entity
from shared.domain.bases.repository import RepositoryABC


class SQLActiveRepository[TEntity: Entity, TModel: ActiveRecordBaseModel](
    RepositoryABC[TEntity]
):
    """Implementation repository base dùng SQLActive (SQLAlchemy async).

    Tham số kiểu:
        TEntity: Kiểu entity domain.
        TModel:  Kiểu ORM model SQLAlchemy/SQLActive tương ứng.

    Subclass BẮT BUỘC implement:
        - model_class (property)  — trả về class ORM model cụ thể
        - _apply_update           — ánh xạ các field từ entity lên model row đã fetch

    Subclass CÓ THỂ override:
        - create   — khi cần chuyển kwargs (ví dụ: hashed password) vào model.from_entity()
        - update   — tương tự create

    Ví dụ:
        class SQLiteCandidateRepository(
            SQLActiveRepository[Candidate, CandidateModel]
        ):
            @property
            def model_class(self) -> type[CandidateModel]:
                return CandidateModel

            def _apply_update(
                self, model: CandidateModel, entity: Candidate, **kwargs: Any
            ) -> None:
                model.full_name    = entity.full_name
                model.email        = entity.email
                model.phone_number = entity.phone_number
                # ... các field còn lại
    """

    def __init__(self, conn: DBConnection) -> None:
        self._conn = conn
        self._session = conn.async_scoped_session

    # ------------------------------------------------------------------
    # Phương thức abstract — subclass phải implement
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def model_class(self) -> type[TModel]:
        """Trả về class ORM model cụ thể (ví dụ: CandidateModel)."""
        ...

    @abstractmethod
    def _apply_update(self, model: TModel, entity: TEntity, **kwargs: Any) -> None:
        """Ánh xạ các field của entity lên model row đã được fetch từ database.

        Được gọi bởi update() sau khi fetch row. Chỉ mutate *model* tại chỗ;
        KHÔNG gọi model.save() — update() sẽ tự xử lý việc đó.
        """
        ...

    # ------------------------------------------------------------------
    # Triển khai RepositoryABC
    # ------------------------------------------------------------------

    async def get_by_id(self, id_: UUID) -> TEntity | None:
        """Tìm entity theo khóa chính. Trả về None nếu không tìm thấy."""
        model = await self.model_class.get(id_)
        return model.to_entity() if model else None

    async def get_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, TEntity]:
        """Lấy nhiều entity theo danh sách khóa chính trong MỘT query (WHERE ... IN).

        Trả về dict map id -> entity; id không tồn tại đơn giản là vắng mặt.
        """
        unique_ids = list(dict.fromkeys(ids))
        if not unique_ids:
            return {}
        models = await self.model_class.filter(
            self.model_class.id.in_(unique_ids)
        ).all()
        return {model.id: model.to_entity() for model in models}

    async def all(self, odata_options: ODataQueryOptions) -> list[TEntity]:
        """Lấy danh sách entity có hỗ trợ lọc, sắp xếp và phân trang qua OData."""
        query = apply_to_sqlalchemy_query(odata_options, self.model_class)
        result = await execute(self._session, query)
        return [row.to_entity() for row in result.scalars().all()]

    async def create(self, entity: TEntity, **kwargs: Any) -> TEntity:
        """Lưu entity mới vào database.

        Gọi model_class.from_entity(entity, **kwargs) để subclass có thể
        chuyển tiếp kwargs (ví dụ: hashed password) vào factory method.
        """
        model = self.model_class.from_entity(entity, **kwargs)
        await model.save()
        return model.to_entity()

    async def update(self, entity: TEntity, **kwargs: Any) -> TEntity | None:
        """Cập nhật entity đã tồn tại.

        Fetch row theo PK, ủy quyền ánh xạ field cho _apply_update(),
        sau đó save. Trả về None nếu bản ghi không còn tồn tại.
        """
        model = await self.model_class.get(entity.id)
        if not model:
            return None

        self._apply_update(model, entity, **kwargs)
        await model.save()
        return model.to_entity()

    async def delete(self, id_: UUID) -> None:
        """Xóa cứng bản ghi. Không làm gì nếu không tìm thấy."""
        model = await self.model_class.get(id_)
        if model:
            await model.delete()

    async def count(self, odata_options: ODataQueryOptions | None = None) -> int:
        """Đếm tổng số bản ghi, có thể lọc theo OData options."""
        if odata_options:
            query = apply_to_sqlalchemy_query(odata_options, self.model_class)
            result = await execute(self._session, query)
            return result.scalar_one()
        return await self.model_class.count()
