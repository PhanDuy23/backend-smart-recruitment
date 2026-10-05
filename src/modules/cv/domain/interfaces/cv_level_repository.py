from abc import abstractmethod

from modules.cv.cv_profile.domain.entities.cv_level import CvLevel
from shared.domain.bases.repository import RepositoryABC


class CvLevelRepositoryABC(RepositoryABC[CvLevel]):
    """Interface repository cho bảng tra cứu CvLevel.

    Kế thừa các thao tác CRUD chuẩn từ RepositoryABC[CvLevel]:
        get_by_id, all, create, update, delete, count

    CvLevel là dữ liệu dùng chung toàn hệ thống (không phân theo tenant),
    nên phương thức all() kế thừa không cần lọc theo tenant.

    Bổ sung các phương thức truy vấn đặc thù của domain.
    """

    @abstractmethod
    async def get_by_name(self, name: str) -> CvLevel | None:
        """Tìm cấp độ CV theo tên (phân biệt hoa/thường). Trả về None nếu không tìm thấy."""
        ...
