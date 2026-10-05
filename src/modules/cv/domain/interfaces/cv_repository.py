from abc import abstractmethod
from uuid import UUID

from odata_v4_query import ODataQueryOptions

from modules.cv.cv_profile.domain.entities.cv import Cv
from shared.domain.bases.repository import RepositoryABC


class CvRepositoryABC(RepositoryABC[Cv]):
    """Interface repository cho aggregate Cv.

    Kế thừa các thao tác CRUD chuẩn từ RepositoryABC[Cv]:
        get_by_id, all, create, update, delete, count

    Bổ sung các phương thức truy vấn đặc thù của domain.
    """

    @abstractmethod
    async def all_by_candidate(
        self,
        candidate_id: UUID,
        odata_options: ODataQueryOptions | None = None,
    ) -> list[Cv]:
        """Lấy tất cả CV thuộc về một ứng viên, có thể lọc/phân trang qua OData."""
        ...
