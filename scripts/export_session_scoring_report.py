"""Xuất báo cáo chấm điểm chi tiết cho mọi CV trong một recruitment session."""

# ruff: noqa: T201, E402

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from core.config import settings
from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.scoring.application.cv_scoring_orchestrator import CvScoringOrchestrator
from modules.scoring.application.scorers.domain_scorer import DomainScorer
from modules.scoring.application.scorers.education_scorer import EducationScorer
from modules.scoring.application.scorers.exp_depth_scorer import ExpDepthScorer
from modules.scoring.application.scorers.hard_filter import HardFilter
from modules.scoring.application.scorers.lang_cert_scorer import LangCertScorer
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.scorers.tech_skills_scorer import TechSkillsScorer
from modules.scoring.application.scoring_service import ScoringService
from shared.infrastructure.db import init_db


def _build_orchestrator() -> CvScoringOrchestrator:
    service = ScoringService(
        hard_filter=HardFilter(),
        tech_scorer=TechSkillsScorer(),
        exp_scorer=ExpDepthScorer(),
        domain_scorer=DomainScorer(),
        edu_scorer=EducationScorer(),
        lang_scorer=LangCertScorer(),
        penalty_calc=PenaltyCalculator(),
    )
    return CvScoringOrchestrator(service)


def _fmt_num(value: float | Decimal | None) -> str:
    if value is None:
        return '—'
    return f'{float(value):.2f}'


def _penalty_total(penalty: dict | None) -> float:
    if not penalty:
        return 0.0
    return sum(
        float(penalty.get(k) or 0)
        for k in (
            'missing_must_have_penalty',
            'exp_range_penalty',
            'hard_constraint_penalty',
            'job_hopping_penalty',
            'employment_gap_penalty',
            'keyword_stuffing_penalty',
        )
    )


def _render_md(
    *,
    session: RecruitmentSessionModel,
    jd: JobDescriptionModel | None,
    rows: list[dict],
    status_filter: list[str] | None = None,
) -> str:
    now = datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')
    lines = [
        f'# Báo cáo chấm điểm — session `{session.id}`',
        '',
        f'- **Thời điểm xuất:** {now}',
        f'- **Intake / mã phiên:** {session.intake_code or "—"}',
        f'- **JD:** {jd.role if jd else "—"} (`{session.jd_id}`)',
        f'- **Số CV:** {len(rows)}',
        (
            f'- **Lọc cv.status:** {", ".join(status_filter)}'
            if status_filter
            else '- **Lọc cv.status:** (tất cả)'
        ),
        '',
        '## Bảng xếp hạng',
        '',
        '| # | Ứng viên | CV | Điểm | Weighted | Phạt | status | processing |',
        '|---|----------|-----|------|----------|------|--------|------------|',
    ]
    for i, row in enumerate(rows, start=1):
        sc = row.get('score') or {}
        lines.append(
            f'| {i} | {row["candidate"]} | `{row["cv_id"]}` | '
            f'{_fmt_num(row.get("final_score"))} | '
            f'{_fmt_num(sc.get("weighted_sum"))} | '
            f'{_penalty_total(sc.get("penalty")):.1f} | '
            f'{row.get("status", "—")} | {row["processing_status"]} |'
        )

    lines.extend(['', '## Chi tiết từng CV', ''])
    for row in rows:
        sc = row.get('score')
        lines.append(f'### {row["candidate"]}')
        lines.append('')
        lines.append(f'- **CV ID:** `{row["cv_id"]}`')
        lines.append(f'- **Title:** {row.get("title") or "—"}')
        lines.append(f'- **status:** `{row.get("status") or "—"}`')
        lines.append(f'- **processing_status:** `{row["processing_status"]}`')
        if row.get('error_reason'):
            lines.append(f'- **error_reason:** {row["error_reason"]}')
        if not sc:
            lines.append('- **Chưa có `cvs.score`** (chưa chấm hoặc chưa persist).')
            lines.append('')
            continue

        comp = sc.get('component_scores') or {}
        weights = sc.get('weights_used') or {}
        reasons = sc.get('reasons') or {}
        penalty = sc.get('penalty') or {}

        lines.append(f'- **final_score:** {_fmt_num(sc.get("final_score"))}')
        lines.append(f'- **weighted_sum:** {_fmt_num(sc.get("weighted_sum"))}')
        if sc.get('disqualified'):
            lines.append(f'- **disqualified:** có — {sc.get("disqualification_reasons")}')
        if sc.get('has_unevaluated_items'):
            lines.append(
                f'- **has_unevaluated_items:** {sc.get("unevaluated_item_titles")}'
            )

        lines.append('')
        lines.append('| Tiêu chí | Điểm (0–100) | Trọng số |')
        lines.append('|----------|-------------|----------|')
        for key, label in (
            ('tech_skills', 'Kỹ năng'),
            ('experience_depth', 'Chiều sâu KN'),
            ('domain_semantic', 'Domain/focus'),
            ('education', 'Học vấn'),
            ('language_cert', 'NN/Chứng chỉ'),
        ):
            lines.append(
                f'| {label} | {_fmt_num(comp.get(key))} | '
                f'{float(weights.get(key) or 0):.2f} |'
            )

        lines.append('')
        lines.append('**Lý do:**')
        for rk in ('tech', 'exp', 'domain', 'edu', 'lang_cert', 'penalty'):
            if reasons.get(rk):
                lines.append(f'- *{rk}:* {reasons[rk]}')

        if _penalty_total(penalty) > 0 or penalty.get('missing_must_have_skills'):
            lines.append('')
            lines.append('**Penalty breakdown:**')
            if penalty.get('missing_must_have_skills'):
                lines.append(
                    f'- Thiếu must-have: {penalty["missing_must_have_skills"]} '
                    f'(-{penalty.get("missing_must_have_penalty", 0)})'
                )
            for pk, pl in (
                ('exp_range_penalty', 'Thiếu kinh nghiệm'),
                ('keyword_stuffing_penalty', 'Nhồi từ khóa'),
                ('job_hopping_penalty', 'Job hopping'),
                ('employment_gap_penalty', 'Gap việc làm'),
                ('hard_constraint_penalty', 'Hard constraint'),
            ):
                if float(penalty.get(pk) or 0) > 0:
                    lines.append(f'- {pl}: -{penalty[pk]}')
        lines.append('')

    return '\n'.join(lines)


async def main() -> int:
    parser = argparse.ArgumentParser(description='Export session scoring report (Markdown).')
    parser.add_argument('session_id', type=UUID)
    parser.add_argument(
        '-o',
        '--output',
        type=Path,
        help='File .md đầu ra (mặc định: docs/socring/reports/session-<id>.md)',
    )
    parser.add_argument(
        '--rescore',
        action='store_true',
        help='Tính lại điểm bằng ScoringService trước khi xuất.',
    )
    parser.add_argument(
        '--status',
        nargs='+',
        type=str,
        metavar='CV_STATUS',
        help='Lọc cvs.status (vd. ACTIVE DRAFT). Không truyền = mọi status.',
    )
    args = parser.parse_args()

    out_path = args.output or (
        PROJECT_ROOT / 'docs' / 'socring' / 'reports' / f'session-{args.session_id}.md'
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)

    conn = await init_db(settings.database.url)
    orchestrator = _build_orchestrator()

    async with conn.async_sessionmaker() as db:
        session_row = await db.get(RecruitmentSessionModel, args.session_id)
        if session_row is None:
            print(f'Session not found: {args.session_id}', file=sys.stderr)
            return 1
        jd_row = await db.get(JobDescriptionModel, session_row.jd_id)

        stmt = select(CvModel).where(
            CvModel.recruitment_session_id == args.session_id,
            CvModel.deleted_at.is_(None),
        )
        if args.status:
            try:
                status_filter = [CvStatus(s.upper()) for s in args.status]
            except ValueError as err:
                valid = ', '.join(s.value for s in CvStatus)
                print(f'Invalid --status. Use one of: {valid}', file=sys.stderr)
                return 2
            stmt = stmt.where(CvModel.status.in_(status_filter))
        stmt = stmt.options(selectinload(CvModel.candidate)).order_by(
            CvModel.final_score.desc().nulls_last(), CvModel.title
        )
        cvs = (await db.execute(stmt)).scalars().all()

        if args.rescore:
            for cv in cvs:
                await orchestrator.run(cv.id, db)
            await db.commit()
            cvs = (await db.execute(stmt)).scalars().all()

        rows: list[dict] = []
        for cv in cvs:
            cand: CandidateModel | None = cv.candidate
            name = (cand.full_name if cand else None) or cv.title or str(cv.id)
            rows.append({
                'cv_id': str(cv.id),
                'candidate': name,
                'title': cv.title,
                'status': cv.status.value,
                'processing_status': cv.processing_status.value,
                'error_reason': cv.error_reason,
                'final_score': cv.final_score,
                'score': cv.score,
            })

        rows.sort(
            key=lambda r: (
                -(float(r['final_score']) if r['final_score'] is not None else -1),
                r['candidate'],
            ),
        )
        md = _render_md(
            session=session_row,
            jd=jd_row,
            rows=rows,
            status_filter=args.status,
        )

    out_path.write_text(md, encoding='utf-8')
    print(f'Wrote {out_path} ({len(rows)} CVs)')
    return 0


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))