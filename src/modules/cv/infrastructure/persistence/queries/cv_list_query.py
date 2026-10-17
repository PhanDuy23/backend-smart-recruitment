"""Build SQLAlchemy filters for CV list (infrastructure)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement

from modules.cv.application.queries.list_cvs_criteria import (
    CvListSortField,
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
from modules.cv.infrastructure.persistence.models.tables.skill import CvSkillModel, SkillModel
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
)


def _ilike_contains(
    column: ColumnElement, value: str | None
) -> ColumnElement | None:
    if value is None or not str(value).strip():
        return None
    escaped = str(value).strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return column.ilike(f'%{escaped}%', escape='\\')


def _ts_from_unix(ts: float | None) -> datetime | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=UTC).replace(tzinfo=None)


def build_cv_list_id_query(tenant_id: UUID, criteria: ListCvsCriteria) -> Select:  # noqa: C901, PLR0912, PLR0915
    """Select distinct CV ids matching filters (before pagination)."""
    stmt = (
        select(CvModel.id)
        .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
        .where(
            CvModel.tenant_id == tenant_id,
            CvModel.deleted_at.is_(None),
            CandidateModel.deleted_at.is_(None),
        )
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
        if (cond := _ilike_contains(CvModel.title, cv.title)) is not None:
            stmt = stmt.where(cond)
        if cv.status:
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
                    .join(LanguageModel, CvLanguageModel.language_id == LanguageModel.id)
                    .where(
                        CvLanguageModel.cv_id == CvModel.id,
                        or_(*lang_conds),
                    )
                )
            )

    return stmt.distinct()


def apply_sort(stmt: Select, criteria: ListCvsCriteria) -> Select:
    sort = criteria.sort
    descending = sort.order == SortOrder.DESC
    field = sort.field

    if field == CvListSortField.CANDIDATE_FULL_NAME:
        col = CandidateModel.full_name
    elif field == CvListSortField.UPDATED_AT:
        col = CvModel.updated_at
    elif field == CvListSortField.TOTAL_MONTHS_OF_EXPERIENCE:
        col = CvModel.total_months_of_experience
    else:
        col = CvModel.created_at

    return stmt.order_by(col.desc() if descending else col.asc())


def build_count_query(id_query: Select) -> Select:
    return select(func.count()).select_from(id_query.subquery())
