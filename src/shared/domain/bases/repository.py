from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from odata_v4_query import ODataQueryOptions

from shared.domain.bases.entity import Entity


class RepositoryABC[TEntity: Entity](ABC):
    """Interface repository generic dùng chung cho toàn bộ module.

    Tham số kiểu:
        TEntity: Kiểu entity domain mà repository này quản lý.

    Mỗi module tạo interface repository riêng bằng cách kế thừa class này
    và bổ sung các phương thức truy vấn đặc thù của domain.

    Ví dụ:
        class CandidateRepositoryABC(RepositoryABC[Candidate]):
            @abstractmethod
            async def get_by_tenant_and_email(
                self, tenant_id: UUID, email: str
            ) -> Candidate | None: ...
    """

    @abstractmethod
    async def get_by_id(self, id_: UUID) -> TEntity | None:
        """Tìm entity theo khóa chính. Trả về None nếu không tìm thấy."""
        ...

    @abstractmethod
    async def all(self, odata_options: ODataQueryOptions) -> list[TEntity]:
        """Lấy danh sách entity có hỗ trợ lọc, sắp xếp và phân trang qua OData."""
        ...

    @abstractmethod
    async def create(self, entity: TEntity, **kwargs: Any) -> TEntity:
        """Lưu một entity mới vào database và trả về bản đã được lưu.

        Tham số kwargs cho phép các implementation cụ thể nhận thêm dữ liệu
        không lưu trên entity (ví dụ: hashed password của User).
        """
        ...

    @abstractmethod
    async def update(self, entity: TEntity, **kwargs: Any) -> TEntity | None:
        """Cập nhật entity đã tồn tại trong database.

        Trả về entity sau khi cập nhật, hoặc None nếu bản ghi không còn tồn tại.
        """
        ...

    @abstractmethod
    async def delete(self, id_: UUID) -> None:
        """Xóa cứng bản ghi khỏi database.

        Để xóa mềm, hãy set entity.deleted_at rồi gọi update() thay thế.
        Không làm gì nếu bản ghi không tồn tại.
        """
        ...

    @abstractmethod
    async def count(self, odata_options: ODataQueryOptions | None = None) -> int:
        """Đếm tổng số bản ghi, có thể lọc theo OData options."""
        ...
