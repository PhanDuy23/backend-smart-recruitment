"""Pipeline embedding chính - điều phối toàn bộ quá trình embed CV."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlactive import DBConnection

from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.projects import ProjectsEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.skills import SkillsEmbedInputDTO
from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO
from modules.ai.embed.service.project_embed import embed_projects
from modules.ai.embed.service.skill_embed import embed_skills
from modules.ai.embed.service.summary_embed import embed_summary
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO

logger = logging.getLogger(__name__)


def build_embed_input(dto: CvDetailDTO) -> CvEmbedInputDTO:
    """Chuyển CvDetailDTO thành CvEmbedInputDTO.

    Dùng CvDetailDTO làm nguồn vì nó đã có đầy đủ tên skill, language,
    work experience, v.v. — khác với UpsertCvDetailResult chỉ chứa entity
    domain (không có tên skill, chỉ có skill_id).

    Chỉ lấy các field mang ngữ nghĩa tìm kiếm — bỏ metadata thời gian,
    địa điểm, số liệu định danh.
    """
    return CvEmbedInputDTO(
        cv_id=UUID(dto.id),
        summary=dto.summary,
        profile=ProfileEmbedInputDTO(
            total_months_of_experience=dto.total_months_of_experience,
            summary=dto.summary,
        ),
        skills=[
            SkillEmbedInputDTO(
                name=s.name,
                months_of_experience=s.months_of_experience,
                description=s.description,
            )
            for s in dto.skills
            if s.name
        ],
        work_experiences=[
            WorkExperienceEmbedInputDTO(
                company_name=we.company_name,
                position=we.position,
                description=we.description,
                responsibilities=we.responsibilities,
                achievements=we.achievements,
            )
            for we in dto.work_experiences
            if we.company_name and we.position
        ],
        educations=[
            EducationEmbedInputDTO(
                institution=edu.institution,
                degree=edu.degree,
                field_of_study=edu.field_of_study,
                description=edu.description,
            )
            for edu in dto.educations
            if edu.institution
        ],
        projects=[
            ProjectEmbedInputDTO(
                name=proj.name,
                role=proj.role,
                description=proj.description,
                responsibilities=proj.responsibilities,
                achievements=proj.achievements,
            )
            for proj in dto.projects
            if proj.name
        ],
        certificates=[
            CertificateEmbedInputDTO(
                name=cert.name,
                issuing_organization=cert.issuing_organization,
                description=cert.description,
            )
            for cert in dto.certificates
            if cert.name
        ],
    )


async def embedding_cv(input: CvEmbedInputDTO, conn: DBConnection) -> None:
    """Điều phối pipeline embedding cho một CV.

    Kiểm tra từng section, nếu có dữ liệu thì tạo DTO tương ứng
    và gọi service xử lý.

    Args:
        input: Dữ liệu CV đã chuẩn hóa theo CvEmbedInputDTO.
        conn:  DBConnection để lấy async session.
    """
    logger.info('Starting embedding pipeline for cv_id=%s', input.cv_id)

    async with conn.async_sessionmaker() as session:
        # ── Summary ────────────────────────────────────────────────────────────
        if input.summary:
            await embed_summary(
                SummaryEmbedInputDTO(
                    cv_id=input.cv_id,
                    summary=input.summary,
                ),
                session,
            )

        if input.skills:
            await embed_skills(
                SkillsEmbedInputDTO(cv_id=input.cv_id, skills=input.skills),
                session,
            )

        if input.projects:
            await embed_projects(
                ProjectsEmbedInputDTO(cv_id=input.cv_id, projects=input.projects),
                session,
            )

        # TODO: thêm embed cho work_experiences, educations, certificates
        #       khi các service tương ứng được implement.

        await session.commit()

    logger.info('Embedding pipeline completed for cv_id=%s', input.cv_id)
