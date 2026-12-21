"""Build SQLAlchemy filters for CV list (infrastructure)."""

from __future__ import annotations

from datetime import UTC, datetime

from uuid import UUID

from sqlalchemy import Float, and_, case, cast, exists, func, literal, or_, select
from sqlalchemy.orm import aliased
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement

from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType, JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding_model import JdEmbeddingModel
from modules.cv.application.queries.list_cvs_criteria import (
    CvListSortField,
    JdCvMatchAggregate,
    ListCvsCriteria,
    SortOrder,
)
from modules.cv.domain.enums import CvProcessingStatus, CvStatus, Gender
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.certificate import (
    CertificateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_level import CvLevelModel
from modules.cv.infrastructure.persistence.models.tables.education import EducationModel
from modules.cv.infrastructure.persistence.models.tables.language import (
    CvLanguageModel,
    LanguageModel,
)
from modules.cv.infrastructure.persistence.models.tables.project import ProjectModel
from modules.cv.infrastructure.persistence.models.tables.skill import (
    CvSkillModel,
    SkillModel,
)
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
)
from modules.recruitment_sessions.models import RecruitmentSessionModel


def _ilike_contains(column: ColumnElement, value: str | None) -> ColumnElement | None:
    if value is None or not str(value).strip():
        return None
    escaped = (
        str(value).strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    )
    return column.ilike(f'%{escaped}%', escape='\\')


def _ts_from_unix(ts: float | None) -> datetime | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=UTC).replace(tzinfo=None)


def build_cv_list_id_query(criteria: ListCvsCriteria) -> Select:  # noqa: C901, PLR0912, PLR0915
    """Select distinct CV ids matching filters (before pagination)."""
    where_clauses = [
        CvModel.deleted_at.is_(None),
        CandidateModel.deleted_at.is_(None),
    ]
    if criteria.recruitment_session_id is not None:
        where_clauses.append(
            CvModel.recruitment_session_id == criteria.recruitment_session_id
        )
    if criteria.assigned_hr_id is not None:
        where_clauses.append(
            exists().where(
                RecruitmentSessionModel.id == CvModel.recruitment_session_id,
                RecruitmentSessionModel.assigned_hr_id == criteria.assigned_hr_id,
            )
        )
    stmt = (
        select(CvModel.id)
        .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
        .where(*where_clauses)
    )

    if search := (criteria.search or '').strip():
        pattern = f'%{search.replace("%", "\\%").replace("_", "\\_")}%'
        stmt = stmt.where(
            or_(
                CandidateModel.full_name.ilike(pattern, escape='\\'),
                CandidateModel.email.ilike(pattern, escape='\\'),
                CandidateModel.phone_number.ilike(pattern, escape='\\'),
            )
        )

    if criteria.cv:
        cv = criteria.cv
        if cv.ids:
            stmt = stmt.where(CvModel.id.in_(cv.ids))
        if (cond := _ilike_contains(CvModel.title, cv.title)) is not None:
            stmt = stmt.where(cond)
        if cv.statuses:
            stmt = stmt.where(CvModel.status.in_([CvStatus(s) for s in cv.statuses]))
        elif cv.status:
            stmt = stmt.where(CvModel.status == CvStatus(cv.status))
        if cv.processing_status:
            stmt = stmt.where(
                CvModel.processing_status == CvProcessingStatus(cv.processing_status)
            )
        if cv.min_total_months is not None:
            stmt = stmt.where(CvModel.total_months_of_experience >= cv.min_total_months)
        if cv.max_total_months is not None:
            stmt = stmt.where(CvModel.total_months_of_experience <= cv.max_total_months)
        if cv.created_from is not None:
            stmt = stmt.where(CvModel.created_at >= _ts_from_unix(cv.created_from))
        if cv.created_to is not None:
            stmt = stmt.where(CvModel.created_at <= _ts_from_unix(cv.created_to))
        if cv.updated_from is not None:
            stmt = stmt.where(CvModel.updated_at >= _ts_from_unix(cv.updated_from))
        if cv.updated_to is not None:
            stmt = stmt.where(CvModel.updated_at <= _ts_from_unix(cv.updated_to))
        if cv.cv_level_name:
            stmt = stmt.outerjoin(
                CvLevelModel, CvModel.cv_level_id == CvLevelModel.id
            )
            if (cond := _ilike_contains(CvLevelModel.name, cv.cv_level_name)) is not None:
                stmt = stmt.where(cond)

    if criteria.candidate:
        cand = criteria.candidate
        if (cond := _ilike_contains(CandidateModel.address, cand.address)) is not None:
            stmt = stmt.where(cond)
        if cand.gender:
            stmt = stmt.where(CandidateModel.gender == Gender(cand.gender))

    if criteria.skills and criteria.skills.items:
        for item in criteria.skills.items:
            name_cond = _ilike_contains(SkillModel.name, item.name)
            if name_cond is None:
                continue
            skill_conditions = [CvSkillModel.cv_id == CvModel.id, name_cond]
            if item.min_months is not None:
                skill_conditions.extend(
                    [
                        CvSkillModel.months_of_experience.is_not(None),
                        CvSkillModel.months_of_experience >= item.min_months,
                    ]
                )
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(CvSkillModel)
                    .join(SkillModel, CvSkillModel.skill_id == SkillModel.id)
                    .where(and_(*skill_conditions))
                )
            )

    if criteria.work_experience and criteria.work_experience.companies:
        company_conds = [
            c
            for name in criteria.work_experience.companies
            if (c := _ilike_contains(WorkExperienceModel.company_name, name)) is not None
        ]
        if company_conds:
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(WorkExperienceModel)
                    .where(
                        WorkExperienceModel.cv_id == CvModel.id,
                        or_(*company_conds),
                    )
                )
            )

    if criteria.education and criteria.education.institutions:
        inst_conds = [
            c
            for name in criteria.education.institutions
            if (c := _ilike_contains(EducationModel.institution, name)) is not None
        ]
        if inst_conds:
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(EducationModel)
                    .where(
                        EducationModel.cv_id == CvModel.id,
                        or_(*inst_conds),
                    )
                )
            )

    if criteria.project and criteria.project.names:
        proj_conds = [
            c
            for name in criteria.project.names
            if (c := _ilike_contains(ProjectModel.name, name)) is not None
        ]
        if proj_conds:
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(ProjectModel)
                    .where(
                        ProjectModel.cv_id == CvModel.id,
                        or_(*proj_conds),
                    )
                )
            )

    if criteria.certificate and criteria.certificate.names:
        cert_conds = [
            c
            for name in criteria.certificate.names
            if (c := _ilike_contains(CertificateModel.name, name)) is not None
        ]
        if cert_conds:
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(CertificateModel)
                    .where(
                        CertificateModel.cv_id == CvModel.id,
                        or_(*cert_conds),
                    )
                )
            )

    if criteria.language and criteria.language.languages:
        lang_conds = [
            c
            for name in criteria.language.languages
            if (c := _ilike_contains(LanguageModel.name, name)) is not None
        ]
        if lang_conds:
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(CvLanguageModel)
                    .join(
                        LanguageModel, CvLanguageModel.language_id == LanguageModel.id
                    )
                    .where(
                        CvLanguageModel.cv_id == CvModel.id,
                        or_(*lang_conds),
                    )
                )
            )

    return stmt


def _max_cv_jd_req_similarity_subq(
    jd_id: UUID,
    cv_embedding_type: EmbeddingType,
):
    """MAX cosine similarity per cv_id for REQUIREMENTS ↔ many CV chunks."""
    jd_row = aliased(JdEmbeddingModel)
    cv_row = aliased(CvEmbeddingModel)
    similarity = literal(1.0) - cv_row.embedding.cosine_distance(jd_row.embedding)
    return (
        select(
            cv_row.cv_id.label('cv_id'),
            func.max(similarity).label('max_sim'),
        )
        .select_from(cv_row)
        .join(
            jd_row,
            and_(
                jd_row.jd_id == jd_id,
                jd_row.embedding_type == JdEmbeddingType.REQUIREMENTS,
                jd_row.chunk_index == 0,
                cv_row.embedding.isnot(None),
                jd_row.embedding.isnot(None),
            ),
        )
        .where(cv_row.embedding_type == cv_embedding_type)
        .group_by(cv_row.cv_id)
        .subquery()
    )


def _jd_cv_similarity_score_label(
    criteria: ListCvsCriteria,
    jd_id: UUID,
    *,
    allowed_cv_ids: Select | None = None,
) -> Select:
    """JD–CV similarity: 4 cặp; EXPERIENCE/PROJECT = MAX trên chunk.

    - JD description  ↔ CV profile
    - JD skills       ↔ CV skills
    - JD requirements ↔ MAX(CV experience)
    - JD requirements ↔ MAX(CV project)
    """
    jd_desc = aliased(JdEmbeddingModel)
    jd_skills = aliased(JdEmbeddingModel)
    cv_profile = aliased(CvEmbeddingModel)
    cv_skills = aliased(CvEmbeddingModel)
    exp_subq = _max_cv_jd_req_similarity_subq(jd_id, EmbeddingType.EXPERIENCE)
    proj_subq = _max_cv_jd_req_similarity_subq(jd_id, EmbeddingType.PROJECT)

    sim_desc = case(
        (
            and_(
                cv_profile.embedding.isnot(None),
                jd_desc.embedding.isnot(None),
            ),
            literal(1.0) - cv_profile.embedding.cosine_distance(jd_desc.embedding),
        ),
        else_=literal(0.0),
    )
    sim_skills = case(
        (
            and_(
                cv_skills.embedding.isnot(None),
                jd_skills.embedding.isnot(None),
            ),
            literal(1.0) - cv_skills.embedding.cosine_distance(jd_skills.embedding),
        ),
        else_=literal(0.0),
    )
    sim_exp = case(
        (exp_subq.c.max_sim.isnot(None), exp_subq.c.max_sim),
        else_=literal(0.0),
    )
    sim_proj = case(
        (proj_subq.c.max_sim.isnot(None), proj_subq.c.max_sim),
        else_=literal(0.0),
    )

    pair_desc = case(
        (
            and_(
                cv_profile.embedding.isnot(None),
                jd_desc.embedding.isnot(None),
            ),
            1,
        ),
        else_=0,
    )
    pair_skills = case(
        (
            and_(
                cv_skills.embedding.isnot(None),
                jd_skills.embedding.isnot(None),
            ),
            1,
        ),
        else_=0,
    )
    pair_exp = case((exp_subq.c.max_sim.isnot(None), 1), else_=0)
    pair_proj = case((proj_subq.c.max_sim.isnot(None), 1), else_=0)

    total_sim = sim_desc + sim_skills + sim_exp + sim_proj
    pair_count = pair_desc + pair_skills + pair_exp + pair_proj

    if criteria.jd_cv_match_aggregate == JdCvMatchAggregate.SUM:
        match_expr = case((pair_count > 0, total_sim), else_=None)
    else:
        match_expr = case(
            (pair_count > 0, total_sim / cast(pair_count, Float)),
            else_=None,
        )

    stmt = (
        select(
            CvModel.id.label('cv_id'),
            match_expr.label('jd_cv_match_score'),
            pair_count.label('jd_cv_match_pair_count'),
        )
        .select_from(CvModel)
        .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
        .outerjoin(
            jd_desc,
            and_(
                jd_desc.jd_id == jd_id,
                jd_desc.embedding_type == JdEmbeddingType.DESCRIPTION,
                jd_desc.chunk_index == 0,
            ),
        )
        .outerjoin(
            jd_skills,
            and_(
                jd_skills.jd_id == jd_id,
                jd_skills.embedding_type == JdEmbeddingType.SKILLS,
                jd_skills.chunk_index == 0,
            ),
        )
        .outerjoin(
            cv_profile,
            and_(
                cv_profile.cv_id == CvModel.id,
                cv_profile.embedding_type == EmbeddingType.PROFILE,
                cv_profile.chunk_index == 0,
            ),
        )
        .outerjoin(
            cv_skills,
            and_(
                cv_skills.cv_id == CvModel.id,
                cv_skills.embedding_type == EmbeddingType.SKILLS,
                cv_skills.chunk_index == 0,
            ),
        )
        .outerjoin(exp_subq, CvModel.id == exp_subq.c.cv_id)
        .outerjoin(proj_subq, CvModel.id == proj_subq.c.cv_id)
        .where(
            CvModel.deleted_at.is_(None),
            CandidateModel.deleted_at.is_(None),
        )
    )
    if allowed_cv_ids is not None:
        stmt = stmt.where(CvModel.id.in_(allowed_cv_ids))
    return stmt


def apply_sort(
    stmt: Select,
    criteria: ListCvsCriteria,
    *,
    jd_id: UUID | None = None,
    allowed_cv_ids: Select | None = None,
) -> Select:
    sort = criteria.sort
    descending = sort.order == SortOrder.DESC
    field = sort.field

    if field == CvListSortField.JD_CV_SIMILARITY:
        if jd_id is None:
            raise ValueError('jd_id is required for jd_cv_similarity sort')
        inner = _jd_cv_similarity_score_label(
            criteria, jd_id, allowed_cv_ids=allowed_cv_ids
        )
        sim_subq = inner.subquery()
        score_col = sim_subq.c.jd_cv_match_score
        pair_col = sim_subq.c.jd_cv_match_pair_count
        order = (
            score_col.desc().nulls_last()
            if descending
            else score_col.asc().nulls_last()
        )
        return (
            stmt.add_columns(score_col, pair_col)
            .outerjoin(sim_subq, CvModel.id == sim_subq.c.cv_id)
            .order_by(order, CvModel.id.asc())
        )

    if field == CvListSortField.CANDIDATE_FULL_NAME:
        col = CandidateModel.full_name
    elif field == CvListSortField.UPDATED_AT:
        col = CvModel.updated_at
    elif field == CvListSortField.TOTAL_MONTHS_OF_EXPERIENCE:
        col = CvModel.total_months_of_experience
    elif field == CvListSortField.FINAL_SCORE:
        # nulls_last: CV chưa được chấm điểm xếp sau cùng
        order = (
            CvModel.final_score.desc().nulls_last()
            if descending
            else CvModel.final_score.asc().nulls_last()
        )
        return stmt.order_by(order, CvModel.id.asc())
    else:
        col = CvModel.created_at

    return stmt.order_by(col.desc() if descending else col.asc())


def build_count_query(id_query: Select) -> Select:
    return select(func.count()).select_from(id_query.subquery())
