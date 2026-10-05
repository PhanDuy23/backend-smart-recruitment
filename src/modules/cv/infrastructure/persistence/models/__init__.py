from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.models.tables import (  # noqa: F401
    CandidateModel,
    CertificateModel,
    CvFileModel,
    CvLanguageModel,
    CvLevelModel,
    CvModel,
    CvSkillModel,
    EducationModel,
    LanguageModel,
    ProjectModel,
    SkillModel,
    WorkExperienceModel,
)
from shared.infrastructure.db import register_model

# Đăng ký BaseModel của module này để init_db() tạo các bảng khi khởi động
register_model(BaseModel)
