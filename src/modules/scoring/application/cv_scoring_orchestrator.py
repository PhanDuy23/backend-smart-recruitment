"""CvScoringOrchestrator — load data từ DB, map input, gọi ScoringService, lưu kết quả.

Đây là lớp duy nhất biết về DB. ScoringService không touch DB.

Luồng:
  1. Load CvModel (có proven_skills, experience_stats, red_flags từ enrichment)
  2. Load related rows: work_experiences, projects, educations, certificates, cv_languages
  3. Load JD qua recruitment_session
  4. Build ScoringInput qua context_builder
  5. Gọi ScoringService.score()
  6. Serialize ScoringResult → dict, UPDATE cvs.score
"""

from __future__ import annotations

import dataclasses
import logging
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from modules.cv.domain.enums import CvProcessingStatus
from modules.scoring.application.context_builder import (
    build_cv_context,
    build_jd_context,
    build_scoring_input,
)
from modules.scoring.domain.interfaces import IScoringService
from modules.scoring.domain.models import ScoringInput, ScoringResult

logger = logging.getLogger(__name__)


def is_cv_ready_for_scoring(processing_status: object) -> bool:
    """Chấm ranking khi extract đã persist; chưa/chưa cần embedding completed."""
    value = str(getattr(processing_status, 'value', processing_status)).lower()
    if value in (
        CvProcessingStatus.FAILED.value,
        CvProcessingStatus.PENDING.value,
        CvProcessingStatus.REVIEW_REQUIRED.value,
    ):
        return False
    return value in (
        CvProcessingStatus.PROCESSING.value,
        CvProcessingStatus.COMPLETED.value,
    )


def _serialize_result(result: ScoringResult) -> dict:
    """Chuyển ScoringResult thành dict thuần để lưu JSONB.

    Dùng dataclasses.asdict — chỉ hợp lệ khi tất cả field là dataclass/primitive.
    UUID cần convert sang str riêng vì asdict không tự làm.
    """
    raw = dataclasses.asdict(result)
    # UUID không JSON-serializable — convert sang str
    raw['cv_id'] = str(result.cv_id)
    raw['jd_id'] = str(result.jd_id)
    return raw


class CvScoringOrchestrator:
    """Orchestrate toàn bộ quá trình load → score → persist."""

    def __init__(self, scoring_service: IScoringService) -> None:
        self._scoring = scoring_service

    async def load_scoring_input(
        self, cv_id: UUID, session: AsyncSession
    ) -> ScoringInput | None:
        """Load JD + CV từ DB và build ScoringInput (không chấm, không ghi DB)."""
        from modules.cv.infrastructure.persistence.models.tables.certificate import (
            CertificateModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
        from modules.cv.infrastructure.persistence.models.tables.education import (
            EducationModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.language import (
            CvLanguageModel,
            LanguageModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.project import (
            ProjectModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.skill import (
            CvSkillModel,
            SkillModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.work_experience import (
            WorkExperienceModel,
        )
        from modules.recruitment_sessions.models import (
            JobDescriptionModel,
            RecruitmentSessionModel,
        )

        # ── 1. Load CV ────────────────────────────────────────────────────────
        cv: CvModel | None = await session.get(CvModel, cv_id)
        if cv is None:
            logger.warning('scoring: cv_id=%s not found', cv_id)
            return None

        recruitment_session_id = cv.recruitment_session_id

        # ── 2. Load JD via recruitment_session ───────────────────────────────
        rs: RecruitmentSessionModel | None = await session.get(
            RecruitmentSessionModel, recruitment_session_id
        )
        if rs is None:
            logger.warning(
                'scoring: recruitment_session_id=%s not found for cv_id=%s',
                recruitment_session_id,
                cv_id,
            )
            return None

        jd: JobDescriptionModel | None = await session.get(
            JobDescriptionModel, rs.jd_id
        )
        if jd is None:
            logger.warning(
                'scoring: jd_id=%s not found for cv_id=%s', rs.jd_id, cv_id
            )
            return None

        # ── 3. Load related CV rows ───────────────────────────────────────────
        work_rows = (
            (
                await session.execute(
                    select(WorkExperienceModel)
                    .where(WorkExperienceModel.cv_id == cv_id)
                    .order_by(WorkExperienceModel.created_at, WorkExperienceModel.id)
                )
            )
            .scalars()
            .all()
        )

        project_rows = (
            (
                await session.execute(
                    select(ProjectModel)
                    .where(ProjectModel.cv_id == cv_id)
                    .order_by(ProjectModel.created_at, ProjectModel.id)
                )
            )
            .scalars()
            .all()
        )

        edu_rows = (
            (
                await session.execute(
                    select(EducationModel).where(EducationModel.cv_id == cv_id)
                )
            )
            .scalars()
            .all()
        )

        cert_rows = (
            (
                await session.execute(
                    select(CertificateModel).where(CertificateModel.cv_id == cv_id)
                )
            )
            .scalars()
            .all()
        )

        lang_rows = (
            (
                await session.execute(
                    select(CvLanguageModel, LanguageModel)
                    .join(
                        LanguageModel,
                        LanguageModel.id == CvLanguageModel.language_id,
                    )
                    .where(CvLanguageModel.cv_id == cv_id)
                )
            )
            .all()
        )

        skill_rows = (
            (
                await session.execute(
                    select(CvSkillModel, SkillModel)
                    .join(SkillModel, SkillModel.id == CvSkillModel.skill_id)
                    .where(CvSkillModel.cv_id == cv_id)
                )
            )
            .all()
        )

        # ── 4. Map sang scoring dicts ─────────────────────────────────────────
        work_dicts = [
            {
                'position': w.position,
                'company_name': w.company_name,
                'employment_type': (
                    w.employment_type.value if w.employment_type else None
                ),
                'duration_months': w.duration_months,
                'skills_canonical': w.skills_canonical or [],
                'domains': w.domains or [],
                'technical_focus': w.technical_focus or [],
                'depth_evaluation': w.depth_evaluation,
            }
            for w in work_rows
        ]

        project_dicts = [
            {
                'name': p.name,
                'duration_months': p.duration_months,
                'skills_canonical': p.skills_canonical or [],
                'domains': p.domains or [],
                'technical_focus': p.technical_focus or [],
                'depth_evaluation': p.depth_evaluation,
            }
            for p in project_rows
        ]

        edu_dicts = [
            {
                'degree': e.degree,
                'field_of_study': e.field_of_study,
                'is_tech_major': e.is_tech_major,
                'gpa': e.gpa,
                'gpa_scale': float(e.gpa_scale) if e.gpa_scale is not None else None,
            }
            for e in edu_rows
        ]

        cert_dicts = [
            {
                'name': c.name,
                'issuing_organization': c.issuing_organization,
                'credibility_tier': c.credibility_tier,
                'expiration_date': (
                    c.expiration_date.date() if c.expiration_date else None
                ),
            }
            for c in cert_rows
        ]

        lang_dicts = [
            {
                'language_name': lang_model.name,
                'proficiency': (
                    cv_lang.proficiency.value
                    if cv_lang.proficiency else None
                ),
                'certificate': cv_lang.certificate,
            }
            for cv_lang, lang_model in lang_rows
        ]

        # declared_skills từ cv_skills join
        declared_skill_dicts = [
            {'canonical': skill.canonical or skill.name.lower()}
            for _, skill in skill_rows
            if skill.name
        ]

        # proven_skills từ cvs.proven_skills (JSONB đã lưu sau enrichment)
        proven_skills_raw: list[dict] = cv.proven_skills or []

        # experience_stats từ cvs.experience_stats
        exp_stats: dict = cv.experience_stats or {}
        all_domains: list[str] = exp_stats.get('domains', [])
        all_technical_focus: list[str] = exp_stats.get('technical_focus', [])

        # red_flags từ cvs.red_flags
        red_flags: dict = cv.red_flags or {}

        # ── 5. Build contexts ─────────────────────────────────────────────────
        education_obj: dict = jd.education or {}
        certifications_obj: dict = jd.certifications or {}
        weights_dict: dict = jd.scoring_weights or {}

        jd_ctx = build_jd_context(
            jd_id=jd.id,
            level=jd.level or None,
            role=jd.role or '',
            skill_or_groups=list(jd.skill_or_groups or []),
            must_have_skills=[
                {
                    'canonical': s.get('canonical') or (s.get('name') or '').lower(),
                    'min_proficiency': s.get('min_proficiency'),
                }
                for s in (jd.must_have_skills or [])
            ],
            nice_to_have_skills=[
                {
                    'canonical': s.get('canonical') or (s.get('name') or '').lower(),
                }
                for s in (jd.nice_to_have_skills or [])
            ],
            min_experience_months=jd.min_experience_months,
            max_experience_months=jd.max_experience_months,
            domains=list(jd.domains or []),
            technical_focus=list(jd.technical_focus or []),
            required_degree=education_obj.get('required_degree', 'none'),
            preferred_majors=education_obj.get('preferred_majors', []),
            education_is_strict=education_obj.get('is_strict', False),
            languages=[
                {
                    'language': lang.get('language', ''),
                    'requirement_type': lang.get('requirement_type', 'none'),
                    'min_level': lang.get('min_level'),
                }
                for lang in (jd.languages or [])
            ],
            cert_required=certifications_obj.get('required', []),
            cert_preferred=certifications_obj.get('preferred', []),
            scoring_weights=weights_dict if weights_dict else None,
            description=jd.description or '',
        )

        cv_ctx = build_cv_context(
            cv_id=cv_id,
            proven_skills=proven_skills_raw,
            declared_skills=declared_skill_dicts,
            work_experiences=work_dicts,
            projects=project_dicts,
            total_months_of_experience=cv.total_months_of_experience or 0,
            educations=edu_dicts,
            languages=lang_dicts,
            certificates=cert_dicts,
            all_domains=all_domains,
            all_technical_focus=all_technical_focus,
            job_hopping_detected=red_flags.get('job_hopping_detected', False),
            employment_gaps_months=red_flags.get('employment_gaps_months', 0),
            keyword_stuffing_ratio=red_flags.get('keyword_stuffing_ratio', 0.0),
        )

        return build_scoring_input(jd_ctx, cv_ctx)

    async def run(self, cv_id: UUID, session: AsyncSession) -> ScoringResult | None:
        """Chấm điểm CV và lưu kết quả vào cvs.score.

        Trả về ScoringResult nếu thành công, None nếu thiếu dữ liệu cần thiết.
        Không raise — caller nên bọc bằng try/except và log warning khi None.
        """
        from modules.cv.infrastructure.persistence.models.tables.cv import CvModel

        cv_row: CvModel | None = await session.get(CvModel, cv_id)
        if cv_row is None:
            logger.warning('scoring: cv_id=%s not found', cv_id)
            return None

        if not is_cv_ready_for_scoring(cv_row.processing_status):
            await session.execute(
                update(CvModel)
                .where(CvModel.id == cv_id)
                .values(final_score=None, score=None)
            )
            await session.flush()
            logger.info(
                'scoring: skip cv_id=%s status=%s; cleared leftover score',
                cv_id,
                cv_row.processing_status,
            )
            return None

        scoring_input = await self.load_scoring_input(cv_id, session)
        if scoring_input is None:
            return None

        # ── 6. Score ──────────────────────────────────────────────────────────
        result = self._scoring.score(scoring_input)

        # ── 7. Persist ────────────────────────────────────────────────────────
        serialized = _serialize_result(result)
        await session.execute(
            update(CvModel)
            .where(CvModel.id == cv_id)
            .values(
                final_score=result.final_score,
                score=serialized,
            )
        )
        await session.flush()

        logger.info(
            'scoring: cv_id=%s jd_id=%s final_score=%.2f disqualified=%s',
            cv_id,
            scoring_input.jd.jd_id,
            result.final_score,
            result.disqualified,
        )

        return result
