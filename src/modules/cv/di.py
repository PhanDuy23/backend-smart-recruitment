from dishka import Provider, Scope

from core.config import settings
from modules.cv.application.extraction_detail_writer import ExtractionDetailWriter
from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.application.extraction_worker import CvExtractionWorker
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.use_cases.download_cv_file import DownloadCvFileHandler
from modules.cv.application.use_cases.get_cv_detail import GetCvDetailHandler
from modules.cv.application.use_cases.get_extraction_accuracy import (
    GetExtractionAccuracyHandler,
    ListExtractionAccuracyHandler,
)
from modules.cv.application.use_cases.list_cvs import ListCvsHandler
from modules.cv.application.use_cases.partial_update_candidate import (
    PartialUpdateCandidateHandler,
)
from modules.cv.application.use_cases.partial_update_cv import PartialUpdateCvHandler
from modules.cv.application.use_cases.update_cv_interview_schedule import (
    UpdateCvInterviewScheduleHandler,
)
from modules.cv.application.use_cases.update_cv_note import UpdateCvNoteHandler
from modules.cv.application.use_cases.update_cv_status import UpdateCvStatusHandler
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
from modules.cv.infrastructure.persistence.extracted_cv_writer import (
    ExtractedCvDetailWriter,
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
from modules.email_cv.storage import S3CvStorage


def get_cv_s3_storage() -> S3CvStorage:
    return S3CvStorage(settings.s3)


cv_file_provider = Provider(scope=Scope.APP)
cv_file_provider.provide(get_cv_s3_storage)
cv_file_provider.provide(UploadCvFileHandler)
cv_file_provider.provide(UpsertCvDetailHandler)
cv_file_provider.provide(ExtractedCvDetailWriter, provides=ExtractionDetailWriter)
cv_file_provider.provide(UploadAndExtractCvHandler)
cv_file_provider.provide(CvExtractionJobs)
cv_file_provider.provide(CvExtractionWorker)
cv_file_provider.provide(SQLCvListRepository)
cv_file_provider.provide(ListCvsHandler)
cv_file_provider.provide(RepositoryCvDetailLoader)
cv_file_provider.provide(PartialUpdateCandidateHandler)
cv_file_provider.provide(PartialUpdateCvHandler)
cv_file_provider.provide(UpdateCvNoteHandler)
cv_file_provider.provide(UpdateCvInterviewScheduleHandler)
cv_file_provider.provide(UpdateCvStatusHandler)
cv_file_provider.provide(DownloadCvFileHandler)
cv_file_provider.provide(GetCvDetailHandler)
cv_file_provider.provide(GetExtractionAccuracyHandler)
cv_file_provider.provide(ListExtractionAccuracyHandler)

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
