from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from modules.cv.infrastructure.persistence.models.tables.certificate import (
    CertificateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.cv.infrastructure.persistence.models.tables.cv_level import (
    CvLevelModel,
)
from modules.cv.infrastructure.persistence.models.tables.education import (
    EducationModel,
)
from modules.cv.infrastructure.persistence.models.tables.language import (
    CvLanguageModel,
    LanguageModel,
)
from modules.cv.infrastructure.persistence.models.tables.project import ProjectModel
from modules.cv.infrastructure.persistence.models.tables.skill import (
    CvSkillModel,
    SkillModel,
)
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
)

__all__ = [
    'CandidateModel',
    'CertificateModel',
    'CvFileModel',
    'CvLanguageModel',
    'CvLevelModel',
    'CvModel',
    'CvSkillModel',
    'EducationModel',
    'LanguageModel',
    'ProjectModel',
    'SkillModel',
    'WorkExperienceModel',
]
