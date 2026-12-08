"""Pipeline embedding chính - điều phối toàn bộ quá trình embed CV."""

from __future__ import annotations

import logging
from decimal import Decimal
from uuid import UUID

from sqlactive import DBConnection

from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.profile import (
    ProfileEmbedInputDTO,
    ProfileLanguageEmbedInputDTO,
    ProvenSkillEmbedInputDTO,
)
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO
from modules.ai.embed.service.cv_embed_batch import embed_cv_batch
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO

logger = logging.getLogger(__name__)


def _evidence_quote(depth: object | None) -> str | None:
    if not depth:
        return None
    if isinstance(depth, dict):
        quote = depth.get('evidence_quote')
        return str(quote).strip() if quote else None
    quote = getattr(depth, 'evidence_quote', None)
    return str(quote).strip() if quote else None


def _float(value: Decimal | float | int | None) -> float | None:
    if value is None:
        return None
    return float(value)


def build_embed_input(dto: CvDetailDTO) -> CvEmbedInputDTO:
    """Map CvDetailDTO → embed input (chỉ field ngữ nghĩa, sau enrichment)."""
    stats = dto.experience_stats
    level = dto.level or (dto.cv_level.name if dto.cv_level else None)
    return CvEmbedInputDTO(
        cv_id=UUID(dto.id),
        profile=ProfileEmbedInputDTO(
            title=dto.title,
            level=level,
            total_months_of_experience=dto.total_months_of_experience,
            summary=dto.summary,
            domains=list(stats.domains) if stats else [],
            technical_focus=list(stats.technical_focus) if stats else [],
            proven_skills=[
                ProvenSkillEmbedInputDTO(
                    canonical=p.canonical,
                    total_months_used=p.total_months_used,
                )
                for p in dto.proven_skills
                if p.canonical
            ],
            languages=[
                ProfileLanguageEmbedInputDTO(
                    name=lang.name,
                    certificate=lang.certificate,
                )
                for lang in dto.languages
                if lang.name
            ],
        ),
        skills=[
            SkillEmbedInputDTO(
                name=s.name,
                canonical=s.canonical,
                months_of_experience=s.months_of_experience,
                description=s.description,
            )
            for s in dto.skills
            if s.name
        ],
        work_experiences=[
            WorkExperienceEmbedInputDTO(
                id=we.id,
                company_name=we.company_name,
                position=we.position,
                employment_type=we.employment_type,
                description=we.description,
                responsibilities=we.responsibilities,
                achievements=we.achievements,
                duration_months=we.duration_months,
                domains=list(we.domains or []),
                technical_focus=list(we.technical_focus or []),
                skills_canonical=list(we.skills_canonical or []),
                evidence_quote=_evidence_quote(we.depth_evaluation),
            )
            for we in dto.work_experiences
            if we.company_name or we.position
        ],
        educations=[
            EducationEmbedInputDTO(
                institution=edu.institution,
                degree=edu.degree,
                field_of_study=edu.field_of_study,
                description=edu.description,
                is_tech_major=bool(edu.is_tech_major),
                gpa=_float(edu.gpa),
                gpa_scale=edu.gpa_scale,
            )
            for edu in dto.educations
            if edu.institution
        ],
        projects=[
            ProjectEmbedInputDTO(
                id=proj.id,
                name=proj.name,
                role=proj.role,
                description=proj.description,
                responsibilities=proj.responsibilities,
                achievements=proj.achievements,
                duration_months=proj.duration_months,
                domains=list(proj.domains or []),
                technical_focus=list(proj.technical_focus or []),
                skills_canonical=list(proj.skills_canonical or []),
                evidence_quote=_evidence_quote(proj.depth_evaluation),
            )
            for proj in dto.projects
            if proj.name
        ],
        certificates=[
            CertificateEmbedInputDTO(
                name=cert.name,
                issuing_organization=cert.issuing_organization,
                description=cert.description,
                credibility_tier=cert.credibility_tier,
            )
            for cert in dto.certificates
            if cert.name
        ],
    )


async def embedding_cv(input: CvEmbedInputDTO, conn: DBConnection) -> None:
    """Encode tất cả section CV và commit một lần."""
    logger.info('Starting embedding pipeline for cv_id=%s', input.cv_id)

    async with conn.async_sessionmaker() as session:
        await embed_cv_batch(input, session)
        await session.commit()

    logger.info('Embedding pipeline completed for cv_id=%s', input.cv_id)