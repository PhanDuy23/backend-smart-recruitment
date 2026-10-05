from abc import abstractmethod
from uuid import UUID

from odata_v4_query import ODataQueryOptions

from modules.cv.cv_profile.domain.entities.candidate import Candidate
from shared.domain.bases.repository import RepositoryABC


class CandidateRepositoryABC(RepositoryABC[Candidate]):
    """Interface repository cho aggregate Candidate.

    Kế thừa các thao tác CRUD chuẩn từ RepositoryABC[Candidate]:
        get_by_id, all, create, update, delete, count

    Bổ sung các phương thức truy vấn đặc thù theo tenant.
    """

    @abstractmethod
    async def get_by_tenant_and_email(
        self, tenant_id: UUID, email: str
    ) -> Candidate | None:
        """Tìm ứng viên theo (tenant_id, email). Trả về None nếu không tìm thấy."""
        ...

    @abstractmethod
    async def get_by_tenant_and_phone(
        self, tenant_id: UUID, phone_number: str
    ) -> Candidate | None:
        """Tìm ứng viên theo (tenant_id, phone_number). Trả về None nếu không tìm thấy."""
        ...
