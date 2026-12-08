"""Root aggregator — input đầy đủ để embed một CV."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO


class CvEmbedInputDTO(BaseModel):
    """PROFILE 1 chunk; SKILLS / EDUCATION / CERTIFICATE 1 chunk;
    EXPERIENCE và PROJECT mỗi mục 1 chunk.
    """

    cv_id: UUID
    profile: ProfileEmbedInputDTO = Field(default_factory=ProfileEmbedInputDTO)
    skills: list[SkillEmbedInputDTO] = Field(default_factory=list)
    work_experiences: list[WorkExperienceEmbedInputDTO] = Field(default_factory=list)
    educations: list[EducationEmbedInputDTO] = Field(default_factory=list)
    projects: list[ProjectEmbedInputDTO] = Field(default_factory=list)
    certificates: list[CertificateEmbedInputDTO] = Field(default_factory=list)
