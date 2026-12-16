from __future__ import annotations

from typing import Any
from uuid import UUID

from simple_result import Err, Ok, Result
from sqlalchemy import select, update
from sqlactive import DBConnection

from modules.scoring.application.cv_scoring_orchestrator import CvScoringOrchestrator
from modules.scoring.application.services.session_ranking_eval import (
    evaluate_session_ranking,
    normalize_labels,
)
from modules.scoring.domain.interfaces import IScoringService
from modules.scoring.evaluation.ranking_dashboard import (
    DEFAULT_NDCG_K,
    DEFAULT_POSITIVE_THRESHOLD,
    build_multi_case_ranking_dashboard,
    build_ranking_eval_dashboard,
)
from modules.scoring.evaluation.ranking_eval import evaluate_ranking_fixture_data
from modules.recruitment_sessions.models import RecruitmentSessionModel
from shared.domain.exceptions import NotFoundError


class RecruitmentSessionNotFoundError(NotFoundError):
    def __init__(self, id_: UUID) -> None:
        super().__init__(resource='Recruitment session', id_=id_)


class RankingEvalValidationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class GetSessionRankingEvalHandler:
    def __init__(
        self,
        db_conn: DBConnection,
        orchestrator: CvScoringOrchestrator,
        scoring_service: IScoringService,
    ) -> None:
        self._db_conn = db_conn
        self._orchestrator = orchestrator
        self._scoring = scoring_service

    async def handle(
        self,
        recruitment_session_id: UUID,
        *,
        k: int = DEFAULT_NDCG_K,
        positive_threshold: float = DEFAULT_POSITIVE_THRESHOLD,
    ) -> Result[dict[str, Any], Exception]:
        async with self._db_conn.async_sessionmaker() as session:
            rs = await session.get(RecruitmentSessionModel, recruitment_session_id)
            if rs is None:
                return Err(RecruitmentSessionNotFoundError(recruitment_session_id))
            labels = rs.ranking_eval_labels_json or []
            if not labels:
                return Ok(
                    {
                        'recruitment_session_id': str(recruitment_session_id),
                        'has_labels': False,
                        'message': (
                            'Chưa có nhãn relevance. Gửi PUT /scoring/ranking-eval '
                            'với danh sách {cv_id, relevance} (0–3).'
                        ),
                        'dashboard': None,
                    }
                )
            try:
                report = await evaluate_session_ranking(
                    recruitment_session_id=recruitment_session_id,
                    labels=labels,
                    session=session,
                    orchestrator=self._orchestrator,
                    scoring_service=self._scoring,
                    k=k,
                    positive_threshold=positive_threshold,
                )
            except ValueError as exc:
                return Err(RankingEvalValidationError(str(exc)))
            dashboard = (
                build_ranking_eval_dashboard(report, k=k, positive_threshold=positive_threshold)
                if report.get('evaluated_count')
                else None
            )
            return Ok({**report, 'dashboard': dashboard})


class PutSessionRankingEvalHandler:
    def __init__(
        self,
        db_conn: DBConnection,
        orchestrator: CvScoringOrchestrator,
        scoring_service: IScoringService,
    ) -> None:
        self._db_conn = db_conn
        self._orchestrator = orchestrator
        self._scoring = scoring_service

    async def handle(
        self,
        recruitment_session_id: UUID,
        labels: list[dict[str, Any]],
        *,
        k: int = DEFAULT_NDCG_K,
        positive_threshold: float = DEFAULT_POSITIVE_THRESHOLD,
    ) -> Result[dict[str, Any], Exception]:
        try:
            stored = [
                {'cv_id': str(row['cv_id']), 'relevance': row['relevance']}
                for row in normalize_labels(labels)
            ]
        except (KeyError, ValueError, TypeError) as exc:
            return Err(RankingEvalValidationError(str(exc)))

        async with self._db_conn.async_sessionmaker() as session:
            rs = await session.get(RecruitmentSessionModel, recruitment_session_id)
            if rs is None:
                return Err(RecruitmentSessionNotFoundError(recruitment_session_id))

            await session.execute(
                update(RecruitmentSessionModel)
                .where(RecruitmentSessionModel.id == recruitment_session_id)
                .values(ranking_eval_labels_json=stored)
            )
            try:
                report = await evaluate_session_ranking(
                    recruitment_session_id=recruitment_session_id,
                    labels=stored,
                    session=session,
                    orchestrator=self._orchestrator,
                    scoring_service=self._scoring,
                    k=k,
                    positive_threshold=positive_threshold,
                )
            except ValueError as exc:
                return Err(RankingEvalValidationError(str(exc)))
            await session.commit()

        dashboard = (
            build_ranking_eval_dashboard(report, k=k, positive_threshold=positive_threshold)
            if report.get('evaluated_count')
            else None
        )
        return Ok({**report, 'dashboard': dashboard, 'labels_saved': stored})


class RunFixtureRankingEvalHandler:
    async def handle(
        self,
        fixture: dict[str, Any],
        *,
        k: int = DEFAULT_NDCG_K,
        positive_threshold: float = DEFAULT_POSITIVE_THRESHOLD,
    ) -> Result[dict[str, Any], Exception]:
        report = evaluate_ranking_fixture_data(
            fixture, k=k, positive_threshold=positive_threshold
        )
        wrapped = build_multi_case_ranking_dashboard(
            report, k=k, positive_threshold=positive_threshold
        )
        return Ok(wrapped)