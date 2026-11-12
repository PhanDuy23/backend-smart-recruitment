from dishka import Provider, Scope

from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.application.extraction_worker import CvExtractionWorker
from modules.cv.application.use_cases.list_cvs import ListCvsHandler
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileHandler
from modules.cv.application.use_cases.upsert_cv_detail import UpsertCvDetailHandler
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_language_repository import CvLanguageRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.domain.interfaces.cv_skill_repository import CvSkillRepositoryABC
from modules.cv.domain.interfaces.education_repository import EducationRepositoryABC
from modules.cv.domain.interfaces.language_repository import LanguageRepositoryABC
from modules.cv.domain.interfaces.project_repository import ProjectRepositoryABC
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from modules.cv.domain.interfaces.work_experience_repository import (
    WorkExperienceRepositoryABC,
)
from modules.cv.infrastructure.persistence.repositories.candidate_repository import (
    SQLCandidateRepository,
)
from modules.cv.infrastructure.persistence.repositories.certificate_repository import (
    SQLCertificateRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_file_repository import (
    SQLCvFileRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_language_repository import (
    SQLCvLanguageRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_list_repository import (
    SQLCvListRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_repository import (
    SQLCvRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_skill_repository import (
    SQLCvSkillRepository,
)
from modules.cv.infrastructure.persistence.repositories.education_repository import (
    SQLEducationRepository,
)
from modules.cv.infrastructure.persistence.repositories.language_repository import (
    SQLLanguageRepository,
)
from modules.cv.infrastructure.persistence.repositories.project_repository import (
    SQLProjectRepository,
)
from modules.cv.infrastructure.persistence.repositories.skill_repository import (
    SQLSkillRepository,
)
from modules.cv.infrastructure.persistence.repositories.work_experience_repository import (
    SQLWorkExperienceRepository,
)

cv_file_provider = Provider(scope=Scope.APP)
cv_file_provider.provide(UploadCvFileHandler)
cv_file_provider.provide(UpsertCvDetailHandler)
cv_file_provider.provide(UploadAndExtractCvHandler)
cv_file_provider.provide(CvExtractionJobs)
cv_file_provider.provide(CvExtractionWorker)
cv_file_provider.provide(SQLCvListRepository)
cv_file_provider.provide(ListCvsHandler)

# ── Aggregate roots ────────────────────────────────────────────────────────────
cv_file_provider.provide(SQLCandidateRepository, provides=CandidateRepositoryABC)
cv_file_provider.provide(SQLCvRepository, provides=CvRepositoryABC)
cv_file_provider.provide(SQLCvFileRepository, provides=CvFileRepositoryABC)

# ── CV child entities ──────────────────────────────────────────────────────────
cv_file_provider.provide(SQLEducationRepository, provides=EducationRepositoryABC)
cv_file_provider.provide(
    SQLWorkExperienceRepository, provides=WorkExperienceRepositoryABC
)
cv_file_provider.provide(SQLProjectRepository, provides=ProjectRepositoryABC)
cv_file_provider.provide(SQLCertificateRepository, provides=CertificateRepositoryABC)

# ── Lookup + join tables ───────────────────────────────────────────────────────
cv_file_provider.provide(SQLSkillRepository, provides=SkillRepositoryABC)
cv_file_provider.provide(SQLCvSkillRepository, provides=CvSkillRepositoryABC)
cv_file_provider.provide(SQLLanguageRepository, provides=LanguageRepositoryABC)
cv_file_provider.provide(SQLCvLanguageRepository, provides=CvLanguageRepositoryABC)
