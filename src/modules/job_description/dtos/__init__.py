"""DTOs cho module job_description."""

from .common import (
    CertificationsRequirementDTO,
    ContactInfoDTO,
    EducationRequirementDTO,
    EmploymentType,
    ExperienceRangeDTO,
    HrTransitionStatus,
    JdStatus,
    LanguageRequirementDTO,
    LanguageRequirementType,
    MustHaveSkillDTO,
    NiceToHaveSkillDTO,
    ParseStatus,
    Proficiency,
    RequiredDegree,
    ScoringWeightsDTO,
    SkillOrGroupDTO,
    SkillsConfigDTO,
    WorkMode,
    WorkplaceDTO,
)
from .jd_request import (
    AutoFillJdRequest,
    CreateJdRequest,
    HrRecruitmentInfoRequest,
    UpdateJdRequest,
    UpdateStatusRequest,
)
from .jd_response import (
    AutoFillJdResponse,
    JdApprovalHistoryItem,
    JdResponse,
    JdSummaryResponse,
    SkillsConfigResponseDTO,
)

__all__ = [
    # common
    'CertificationsRequirementDTO',
    'ContactInfoDTO',
    'EducationRequirementDTO',
    'EmploymentType',
    'ExperienceRangeDTO',
    'HrTransitionStatus',
    'JdStatus',
    'LanguageRequirementDTO',
    'LanguageRequirementType',
    'MustHaveSkillDTO',
    'NiceToHaveSkillDTO',
    'ParseStatus',
    'Proficiency',
    'RequiredDegree',
    'ScoringWeightsDTO',
    'SkillOrGroupDTO',
    'SkillsConfigDTO',
    'WorkMode',
    'WorkplaceDTO',
    # request
    'AutoFillJdRequest',
    'CreateJdRequest',
    'HrRecruitmentInfoRequest',
    'UpdateJdRequest',
    'UpdateStatusRequest',
    # response
    'AutoFillJdResponse',
    'JdApprovalHistoryItem',
    'JdResponse',
    'JdSummaryResponse',
    'SkillsConfigResponseDTO',
]
