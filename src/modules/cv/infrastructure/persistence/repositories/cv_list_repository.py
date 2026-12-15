from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import defer, noload, selectinload
from sqlactive import DBConnection, execute
from modules.recruitment_sessions.models import RecruitmentSessionModel

from modules.cv.application.exceptions import JdCvSimilaritySortError
from modules.cv.application.queries.list_cvs_criteria import (
    CvListExpand,
    CvListSortField,
    ListCvsCriteria,
)
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_level import CvLevelModel
from modules.cv.infrastructure.persistence.models.tables.language import CvLanguageModel
from modules.cv.infrastructure.persistence.models.tables.skill import CvSkillModel
from modules.cv.infrastructure.persistence.queries.cv_list_query import (
    apply_sort,
    build_count_query,
    build_cv_list_id_query,
)
from modules.cv.infrastructure.persistence.queries.jd_cv_match_pairs import (
    build_jd_match_by_cv_id,
)
from modules.cv.presentation.dtos.jd_cv_match import JdCvMatchDTO


class SQLCvListRepository:
    def __init__(self, conn: DBConnection) -> None:
        self._session = conn.async_scoped_session

    async def list_filtered(
        self,
        criteria: ListCvsCriteria,
    ) -> tuple[
        list[CvModel],
        dict[UUID, CvLevelModel | None],
        int,
        dict[UUID, JdCvMatchDTO],
    ]:
        id_query = build_cv_list_id_query(criteria)
        count_result = await execute(self._session, build_count_query(id_query))
        total = int(count_result.scalar_one())

        if total == 0:
            return [], {}, 0, {}

        jd_id: UUID | None = None
        if criteria.sort.field == CvListSortField.JD_CV_SIMILARITY:
            if criteria.recruitment_session_id is None:
                raise JdCvSimilaritySortError(
                    'recruitment_session_id is required for jd_cv_similarity sort.',
                    status_code=422,
                )
            async with self._session() as session:
                dialect = session.bind.dialect.name
            if dialect != 'postgresql':
                raise JdCvSimilaritySortError(
                    'JD–CV similarity sort requires PostgreSQL with the pgvector extension.',
                    status_code=501,
                )
            sess_result = await execute(
                self._session,
                select(RecruitmentSessionModel.jd_id).where(
                    RecruitmentSessionModel.id == criteria.recruitment_session_id
                ),
            )
            row = sess_result.one_or_none()
            if row is None:
                raise JdCvSimilaritySortError(
                    'Recruitment session not found.', status_code=404
                )
            jd_id = row[0]

        if criteria.sort.field == CvListSortField.JD_CV_SIMILARITY:
            page_ids_stmt = apply_sort(
                select(CvModel.id)
                .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
                .where(CvModel.id.in_(id_query)),
                criteria,
                jd_id=jd_id,
                allowed_cv_ids=id_query,
            )
        else:
            page_ids_stmt = apply_sort(id_query, criteria)
        page_ids_stmt = page_ids_stmt.offset(criteria.skip).limit(criteria.page_size)
        ids_result = await execute(self._session, page_ids_stmt)
        cv_rows = ids_result.all()
        cv_ids = [r[0] for r in cv_rows]
        jd_match_by_id: dict[UUID, JdCvMatchDTO] = {}
        if criteria.sort.field == CvListSortField.JD_CV_SIMILARITY:
            assert jd_id is not None
            sort_scores: dict[UUID, tuple[float | None, int]] = {}
            for row in cv_rows:
                cv_id = row[0]
                pair_count = int(row[2] or 0) if len(row) > 2 else 0
                raw_score = row[1]
                score = float(raw_score) if raw_score is not None else None
                sort_scores[cv_id] = (score, pair_count)
            jd_match_by_id = await build_jd_match_by_cv_id(
                self._session,
                jd_id=jd_id,
                recruitment_session_id=criteria.recruitment_session_id,
                cv_ids=cv_ids,
                aggregate=criteria.jd_cv_match_aggregate,
                sort_scores=sort_scores,
            )
        if not cv_ids:
            return [], {}, total, jd_match_by_id

        load_stmt = select(CvModel).where(CvModel.id.in_(cv_ids))
        if criteria.expand == CvListExpand.BASIC:
            deferred_cols = [
                defer(CvModel.cv_structured_json),
                defer(CvModel.score),
                defer(CvModel.experience_stats),
                defer(CvModel.proven_skills),
                defer(CvModel.red_flags),
                defer(CvModel.summary),
            ]
            if criteria.sort.field != CvListSortField.FINAL_SCORE:
                deferred_cols.append(defer(CvModel.final_score))
            load_stmt = load_stmt.options(
                *deferred_cols,
                selectinload(CvModel.candidate),
                selectinload(CvModel.files),
                noload(CvModel.work_experiences),
                noload(CvModel.educations),
                noload(CvModel.projects),
                noload(CvModel.certificates),
                noload(CvModel.cv_skills),
                noload(CvModel.cv_languages),
            )
        elif criteria.expand == CvListExpand.SUMMARY:
            load_stmt = load_stmt.options(
                defer(CvModel.cv_structured_json),
                defer(CvModel.score),
                defer(CvModel.experience_stats),
                defer(CvModel.proven_skills),
                defer(CvModel.red_flags),
                selectinload(CvModel.candidate),
                selectinload(CvModel.files),
                selectinload(CvModel.work_experiences),
                selectinload(CvModel.educations),
                selectinload(CvModel.projects),
                selectinload(CvModel.certificates),
                selectinload(CvModel.cv_skills).selectinload(CvSkillModel.skill),
                selectinload(CvModel.cv_languages).selectinload(
                    CvLanguageModel.language
                ),
            )
        else:
            load_stmt = load_stmt.options(
                selectinload(CvModel.candidate),
                selectinload(CvModel.files),
                selectinload(CvModel.work_experiences),
                selectinload(CvModel.educations),
                selectinload(CvModel.projects),
                selectinload(CvModel.certificates),
                selectinload(CvModel.cv_skills).selectinload(CvSkillModel.skill),
                selectinload(CvModel.cv_languages).selectinload(
                    CvLanguageModel.language
                ),
            )
        load_result = await execute(self._session, load_stmt)
        by_id = {m.id: m for m in load_result.scalars().all()}
        ordered = [by_id[i] for i in cv_ids if i in by_id]

        level_ids = {cv.cv_level_id for cv in ordered if cv.cv_level_id}
        levels: dict[UUID, CvLevelModel | None] = {}
        if level_ids:
            lvl_result = await execute(
                self._session,
                select(CvLevelModel).where(CvLevelModel.id.in_(level_ids)),
            )
            levels = {lvl.id: lvl for lvl in lvl_result.scalars().all()}

        return ordered, levels, total, jd_match_by_id
