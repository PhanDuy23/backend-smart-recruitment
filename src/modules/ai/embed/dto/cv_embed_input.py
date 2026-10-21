"""Root aggregator — cấu trúc input đầy đủ để embed một CV.

Được tạo từ CvDetailDTO trước khi đưa vào embedding pipeline.
Mỗi section sẽ được xử lý riêng theo EmbeddingType tương ứng.

Luồng sử dụng:
    CvDetailDTO (presentation)
        → CvEmbedInputDTO (embed input)
            → text chunk theo từng EmbeddingType
                → vector embeddings → cv_embeddings table
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel

from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO


class CvEmbedInputDTO(BaseModel):
    """Toàn bộ dữ liệu cần thiết để embed một CV.
        - **Summary:** 1 chunking
    - **Skills:** 1
    - **Company:** mỗi công ty 1 chunking
    - **Project:** mỗi project 1 chunking
    - **Education:** 1
    - **Certification:** 1
    """

    cv_id: UUID
    summary: str | None = None

    # ── Sections ───────────────────────────────────────────────────────────────
    profile: ProfileEmbedInputDTO
    skills: list[SkillEmbedInputDTO] = []
    work_experiences: list[WorkExperienceEmbedInputDTO] = []
    educations: list[EducationEmbedInputDTO] = []
    projects: list[ProjectEmbedInputDTO] = []
    certificates: list[CertificateEmbedInputDTO] = []
