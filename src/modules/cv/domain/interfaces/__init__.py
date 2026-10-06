from modules.cv.domain.interfaces.candidate_repository import (
    CandidateRepositoryABC,
)
from modules.cv.domain.interfaces.cv_file_repository import (
    CvFileRepositoryABC,
)
from modules.cv.domain.interfaces.cv_level_repository import (
    CvLevelRepositoryABC,
)
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC

__all__ = [
    'CandidateRepositoryABC',
    'CvFileRepositoryABC',
    'CvLevelRepositoryABC',
    'CvRepositoryABC',
]
