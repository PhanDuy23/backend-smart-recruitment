from __future__ import annotations

from uuid import UUID

from simple_result import Err, Ok, Result
from sqlalchemy import select
from sqlactive import DBConnection

from modules.cv.application.exceptions import CvNotFoundError
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.services.extraction_accuracy import (
    DEFAULT_MONTHS_TOLERANCE,
    build_extraction_accuracy_dashboard,
    compare_extraction_baseline,
)
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel


class GetExtractionAccuracyHandler:
    def __init__(
        self,
        cv_repo: CvRepositoryABC,
        loader: RepositoryCvDetailLoader,
    ) -> None:
        self._cv_repo = cv_repo
        self._loader = loader

    async def handle(
        self,
        cv_id: UUID,
        *,
        months_tolerance: int = DEFAULT_MONTHS_TOLERANCE,
    ) -> Result[dict, Exception]:
        cv = await self._cv_repo.get_by_id(cv_id)
        if cv is None or cv.is_deleted:
            return Err(CvNotFoundError(cv_id))
        baseline = cv.extraction_baseline_json
        if not baseline:
            return Ok(
                {
                    'cv_id': str(cv_id),
                    'has_baseline': False,
                    'message': (
                        'No extraction baseline. Re-upload after migration or '
                        'complete extract on a new CV.'
                    ),
                }
            )
        detail = await self._loader.load(cv_id)
        if detail is None:
            return Err(CvNotFoundError(cv_id))
        report = compare_extraction_baseline(
            baseline, detail, months_tolerance=months_tolerance
        )
        return Ok({'cv_id': str(cv_id), 'has_baseline': True, **report})


class ListExtractionAccuracyHandler:
    def __init__(
        self,
        db_conn: DBConnection,
        accuracy: GetExtractionAccuracyHandler,
    ) -> None:
        self._db_conn = db_conn
        self._accuracy = accuracy

    async def handle(
        self,
        recruitment_session_id: UUID,
        *,
        months_tolerance: int = DEFAULT_MONTHS_TOLERANCE,
    ) -> Result[dict, Exception]:
        async with self._db_conn.async_sessionmaker() as session:
            rows = (
                await session.execute(
                    select(CvModel.id).where(
                        CvModel.recruitment_session_id == recruitment_session_id,
                        CvModel.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
        reports: list[dict] = []
        for cv_id in rows:
            result = await self._accuracy.handle(
                cv_id, months_tolerance=months_tolerance
            )
            if not result:
                continue
            reports.append(result.unwrap_value())
        return Ok(
            {
                'recruitment_session_id': str(recruitment_session_id),
                **build_extraction_accuracy_dashboard(
                    reports, months_tolerance=months_tolerance
                ),
            }
        )