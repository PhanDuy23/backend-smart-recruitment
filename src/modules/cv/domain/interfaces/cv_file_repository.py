from abc import abstractmethod
from uuid import UUID

from odata_v4_query import ODataQueryOptions

from modules.cv.cv_profile.domain.entities.cv_file import CvFile
from shared.domain.bases.repository import RepositoryABC


class CvFileRepositoryABC(RepositoryABC[CvFile]):
    """Interface repository cho aggregate CvFile.

    Kế thừa các thao tác CRUD chuẩn từ RepositoryABC[CvFile]:
        get_by_id, all, create, update, delete, count

    Lưu ý: CvFile thường không được liệt kê độc lập qua OData —
    file luôn được truy vấn trong ngữ cảnh một CV cụ thể qua all_by_cv().
    Các phương thức all() và count() kế thừa vẫn dùng được cho mục đích
    quản trị hoặc báo cáo.

    Bổ sung các phương thức truy vấn đặc thù của domain.
    """

    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[CvFile]:
        """Lấy tất cả file đính kèm của một CV."""
        ...
