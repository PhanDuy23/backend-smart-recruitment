from uuid import UUID

from sqlalchemy import select, exists
from sqlalchemy.orm import selectinload
from sqlactive import DBConnection, execute
from modules.email_cv.models import GmailCvImport

from modules.cv.application.queries.list_cvs_criteria import ListCvsCriteria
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


class SQLCvListRepository:
    def __init__(self, conn: DBConnection) -> None:
        self._session = conn.async_scoped_session

    async def list_filtered(
        self,
        criteria: ListCvsCriteria,
    ) -> tuple[list[CvModel], dict[UUID, CvLevelModel | None], int]:
        id_query = build_cv_list_id_query(criteria).where(
            ~exists().where(
                GmailCvImport.cv_id == CvModel.id,
                GmailCvImport.intake_status != 'ACCEPTED',
            )
        )
        count_result = await execute(self._session, build_count_query(id_query))
        total = int(count_result.scalar_one())

        if total == 0:
            return [], {}, 0

        page_ids_stmt = apply_sort(
            select(CvModel.id)
            .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
            .where(CvModel.id.in_(id_query)),
            criteria,
        )
        page_ids_stmt = page_ids_stmt.offset(criteria.skip).limit(criteria.page_size)
        ids_result = await execute(self._session, page_ids_stmt)
        cv_ids = list(ids_result.scalars().all())
        if not cv_ids:
            return [], {}, total

        load_stmt = (
            select(CvModel)
            .where(CvModel.id.in_(cv_ids))
            .options(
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
        )
        load_result = await execute(self._session, load_stmt)
        by_id = {m.id: m for m in load_result.scalars().all()}
        ordered = [by_id[i] for i in cv_ids if i in by_id]

        level_ids = {cv.cv_level_id for cv in ordered if cv.cv_level_id}
        levels: dict[UUID, CvLevelModel | None] = {}
        for level_id in level_ids:
            levels[level_id] = await CvLevelModel.get(level_id)

        return ordered, levels, total
