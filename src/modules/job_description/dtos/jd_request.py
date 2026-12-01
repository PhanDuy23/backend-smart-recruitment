"""Request DTOs cho Job Description."""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .common import (
    CertificationsRequirementDTO,
    EducationRequirementDTO,
    ExperienceRangeDTO,
    HrTransitionStatus,
    LanguageRequirementDTO,
    ScoringWeightsDTO,
    SkillsConfigDTO,
    WorkplaceDTO,
)


# ---------------------------------------------------------------------------
# Hiring Manager — tạo / cập nhật nội dung JD
# ---------------------------------------------------------------------------


class CreateJdRequest(BaseModel):
    """HM tạo mới JD. Không gồm thông tin liên lạc/phúc lợi — HR bổ sung sau."""

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    role: str = Field(min_length=1, max_length=255)
    level: str = Field(default='', max_length=50)
    workplace: WorkplaceDTO = Field(default_factory=WorkplaceDTO)
    experience_range: ExperienceRangeDTO = Field(default_factory=ExperienceRangeDTO)
    skills_config: SkillsConfigDTO = Field(default_factory=SkillsConfigDTO)
    domains: list[str] = Field(default_factory=list, max_length=20)
    technical_focus: list[str] = Field(default_factory=list, max_length=30)
    description: str = Field(default='', max_length=20000)
    education: EducationRequirementDTO = Field(default_factory=EducationRequirementDTO)
    languages: list[LanguageRequirementDTO] = Field(default_factory=list, max_length=10)
    certifications: CertificationsRequirementDTO = Field(
        default_factory=CertificationsRequirementDTO
    )
    scoring_weights: ScoringWeightsDTO = Field(default_factory=ScoringWeightsDTO)


class UpdateJdRequest(BaseModel):
    """HM cập nhật một phần JD — chỉ ghi trường được gửi. Không gồm thông tin HR."""

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    role: str | None = Field(default=None, min_length=1, max_length=255)
    level: str | None = Field(default=None, max_length=50)
    workplace: WorkplaceDTO | None = None
    experience_range: ExperienceRangeDTO | None = None
    skills_config: SkillsConfigDTO | None = None
    domains: list[str] | None = Field(default=None, max_length=20)
    technical_focus: list[str] | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=20000)
    education: EducationRequirementDTO | None = None
    languages: list[LanguageRequirementDTO] | None = Field(default=None, max_length=10)
    certifications: CertificationsRequirementDTO | None = None
    scoring_weights: ScoringWeightsDTO | None = None

    @model_validator(mode='after')
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        return self


class AutoFillJdRequest(BaseModel):
    """HM gửi mô tả thô — hệ thống tự động trích xuất và điền các trường JD.

    Hiện tại trả hard-coded data. Sau sẽ gọi LLM để phân tích description.
    """

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    description: str = Field(min_length=10, max_length=20000)


# ---------------------------------------------------------------------------
# HR Manager — bổ sung thông tin tuyển dụng
# ---------------------------------------------------------------------------


class HrRecruitmentInfoRequest(BaseModel):
    """HR bổ sung phúc lợi và thông tin liên lạc vào JD đang PENDING_COMPLETION."""

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    benefits: str | None = Field(default=None, max_length=20000)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=30)
    application_instructions: str | None = Field(default=None, max_length=10000)

    @field_validator('contact_phone')
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if (
            not re.fullmatch(r'\+?[0-9 ().-]+', value)
            or not 7 <= sum(c.isdigit() for c in value) <= 15
        ):
            raise ValueError(
                'Số điện thoại phải có 7-15 chữ số, có thể kèm +, khoảng trắng, ngoặc hoặc dấu gạch.'
            )
        return value

    @model_validator(mode='after')
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        return self


# ---------------------------------------------------------------------------
# HR Manager — chuyển trạng thái JD
# ---------------------------------------------------------------------------

_STATUS_REASON_REQUIRED: set[str] = {'REJECTED', 'REQUESTED_CHANGES'}


class UpdateStatusRequest(BaseModel):
    """HR chuyển trạng thái JD.

    - COMPLETED         : HR xác nhận JD đã đầy đủ thông tin.
    - APPROVED          : HR Manager phê duyệt JD (reason tuỳ chọn).
    - REJECTED          : Từ chối JD — bắt buộc có reason.
    - REQUESTED_CHANGES : Yêu cầu HM chỉnh sửa lại — bắt buộc có reason.
    """

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    status: HrTransitionStatus
    reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode='after')
    def validate_reason(self):
        if self.status in _STATUS_REASON_REQUIRED:
            if not (self.reason or '').strip():
                raise ValueError(
                    f'Lý do (reason) là bắt buộc khi chuyển sang trạng thái {self.status}.'
                )
        return self
