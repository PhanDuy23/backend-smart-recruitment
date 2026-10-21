from abc import abstractmethod

from modules.cv.domain.entities.candidate import Candidate
from shared.domain.bases.repository import RepositoryABC


class CandidateRepositoryABC(RepositoryABC[Candidate]):
    """Interface repository cho aggregate Candidate.

    Kế thừa các thao tác CRUD chuẩn từ RepositoryABC[Candidate]:
        get_by_id, all, create, update, delete, count

    Bổ sung các phương thức truy vấn đặc thù theo email/số điện thoại.
    """

    @abstractmethod
    async def get_by_email(self, email: str) -> Candidate | None:
        """Tìm ứng viên theo (email). Trả về None nếu không tìm thấy."""
        ...

    @abstractmethod
    async def get_by_phone(self, phone_number: str) -> Candidate | None:
        """Tìm ứng viên theo (phone_number). Trả về None nếu không tìm thấy."""
        ...
