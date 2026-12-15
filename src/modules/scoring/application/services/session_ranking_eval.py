"""Evaluate ranking quality for CVs in a recruitment session (labeled ground truth)."""

from __future__ import annotations

import dataclasses
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.scoring.application.cv_scoring_orchestrator import CvScoringOrchestrator
from modules.scoring.domain.interfaces import IScoringService
from modules.scoring.domain.models import ScoringResult
from modules.scoring.evaluation.explainability import audit_scoring_explainability
from modules.scoring.evaluation.ranking_eval import build_ranking_case_report
from modules.recruitment_sessions.models import RecruitmentSessionModel


def _result_summary(result: ScoringResult) -> dict[str, Any]:
    return {
        'final_score': result.final_score,
        'disqualified': result.disqualified,
        'component_scores': dataclasses.asdict(result.component_scores),
        'penalty_total': result.penalty.total,
        'reasons': dataclasses.asdict(result.reasons),
    }


def normalize_labels(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in raw:
        cv_id = UUID(str(item['cv_id']))
        relevance = float(item['relevance'])
        if relevance < 0 or relevance > 3:
            raise ValueError(f'relevance must be 0–3 for cv_id={cv_id}')
        out.append({'cv_id': cv_id, 'relevance': relevance})
    return out


async def evaluate_session_ranking(
    *,
    recruitment_session_id: UUID,
    labels: list[dict[str, Any]],
    session: AsyncSession,
    orchestrator: CvScoringOrchestrator,
    scoring_service: IScoringService,
    k: int = 10,
    positive_threshold: float = 2.0,
) -> dict[str, Any]:
    rs = await session.get(RecruitmentSessionModel, recruitment_session_id)
    if rs is None:
        raise LookupError('recruitment_session_not_found')

    normalized = normalize_labels(labels)
    cv_ids = [row['cv_id'] for row in normalized]

    rows = (
        await session.execute(
            select(CvModel.id, CvModel.recruitment_session_id).where(
                CvModel.id.in_(cv_ids),
                CvModel.deleted_at.is_(None),
            )
        )
    ).all()
    found = {row[0]: row[1] for row in rows}
    missing = [str(cid) for cid in cv_ids if cid not in found]
    wrong_session = [
        str(cid)
        for cid, sid in found.items()
        if sid != recruitment_session_id
    ]

    scored: list[dict[str, Any]] = []
    relevances: list[float] = []
    explainability_issues: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    jd_id: str | None = None

    for entry in normalized:
        cv_id = entry['cv_id']
        rel = entry['relevance']
        if cv_id not in found or found[cv_id] != recruitment_session_id:
            skipped.append({'cv_id': str(cv_id), 'reason': 'not_in_session'})
            continue

        scoring_input = await orchestrator.load_scoring_input(cv_id, session)
        if scoring_input is None:
            skipped.append({'cv_id': str(cv_id), 'reason': 'scoring_data_unavailable'})
            continue

        jd_id = jd_id or str(scoring_input.jd.jd_id)
        result = scoring_service.score(scoring_input)
        issues = audit_scoring_explainability(result)
        if issues:
            explainability_issues.append({'cv_id': str(cv_id), 'issues': issues})

        row = {
            'cv_id': str(cv_id),
            'relevance': rel,
            'final_score': result.final_score,
            'disqualified': result.disqualified,
            'score_detail': _result_summary(result),
        }
        scored.append(row)
        relevances.append(rel)

    if not scored:
        return {
            'recruitment_session_id': str(recruitment_session_id),
            'jd_id': jd_id,
            'has_labels': bool(labels),
            'evaluated_count': 0,
            'skipped': skipped,
            'missing_cv_ids': missing,
            'wrong_session_cv_ids': wrong_session,
            'message': 'No CVs could be scored for ranking evaluation.',
        }

    case_report = build_ranking_case_report(
        jd_id=jd_id or '',
        scored=scored,
        expert_relevances_list=relevances,
        explainability_issues=explainability_issues,
        k=k,
        positive_threshold=positive_threshold,
    )
    return {
        'recruitment_session_id': str(recruitment_session_id),
        'has_labels': True,
        'label_count': len(normalized),
        'evaluated_count': len(scored),
        'skipped': skipped,
        'missing_cv_ids': missing,
        'wrong_session_cv_ids': wrong_session,
        **case_report,
    }