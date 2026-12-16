"""Truy vấn token/thời gian Gemini CV từ cv_files.extraction_report."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import Float, Integer, cast, func, select

from core.config import settings
from modules.ai.usage.aggregate import (
    by_operation_from_calls,
    finalize_operation_rollups,
    merge_operation_rollups,
    rollup_calls_by_operation,
)
from modules.ai.usage.cost import estimate_cost_usd
from modules.ai.usage.dtos import (
    CvFileGeminiUsageDTO,
    CvGeminiUsageSummaryDTO,
    GeminiCallUsageDTO,
    GeminiUsageByOperationDTO,
    GeminiUsageTotalsDTO,
)
from modules.ai.usage.report import gemini_usage_from_extraction_report
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from shared.presentation.responses import PaginationMeta
from modules.recruitment_sessions.service import JdError


class GeminiUsageService:
    def __init__(
        self,
        conn: DBConnection,
    ) -> None:
        self._conn = conn
        self._config = settings.extraction

    async def cv_file_usage(self, cv_file_id: UUID) -> CvFileGeminiUsageDTO:
        async with self._conn.async_sessionmaker() as db:
            file = await db.get(CvFileModel, cv_file_id)
            if file is None:
                raise JdError(404, 'CV file not found.')
            usage = self._usage_from_file(file)
            if usage is None:
                raise JdError(
                    404,
                    'Chưa có dữ liệu token/thời gian Gemini cho file CV này.',
                )
            return usage

    async def cv_summary(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> CvGeminiUsageSummaryDTO:
        token_expr = cast(
            CvFileModel.extraction_report['llm']['totals']['total_tokens'].as_string(),
            Integer,
        )
        prompt_expr = cast(
            CvFileModel.extraction_report['llm']['totals']['prompt_tokens'].as_string(),
            Integer,
        )
        cand_expr = cast(
            CvFileModel.extraction_report['llm']['totals']['candidates_tokens'].as_string(),
            Integer,
        )
        duration_expr = cast(
            CvFileModel.extraction_report['llm']['totals']['duration_ms'].as_string(),
            Float,
        )
        has_llm = CvFileModel.extraction_report['llm'].is_not(None)
        recorded_at = CvFileModel.extraction_report['llm']['recorded_at'].as_string()

        async with self._conn.async_sessionmaker() as db:
            row = (
                await db.execute(
                    select(
                        func.count(CvFileModel.id),
                        func.sum(prompt_expr),
                        func.sum(cand_expr),
                        func.sum(token_expr),
                        func.sum(duration_expr),
                    ).where(has_llm)
                )
            ).one()
            report_rows = (
                await db.execute(
                    select(CvFileModel.extraction_report).where(has_llm)
                )
            ).scalars().all()
            files = (
                await db.execute(
                    select(CvFileModel)
                    .where(has_llm)
                    .order_by(recorded_at.desc().nullslast(), CvFileModel.id.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).scalars().all()

        prompt = _nullable_int(row[1])
        cand = _nullable_int(row[2])
        total_files = int(row[0] or 0)
        items = [item for file in files if (item := self._usage_from_file(file))]
        summary_by_operation = _aggregate_reports_by_operation(
            report_rows, config=self._config
        )
        return CvGeminiUsageSummaryDTO(
            model=self._config.model,
            cv_files_with_usage=total_files,
            total_prompt_tokens=prompt,
            total_candidates_tokens=cand,
            total_tokens=_nullable_int(row[3]),
            total_duration_ms=_nullable_float(row[4]),
            estimated_cost_usd=estimate_cost_usd(
                prompt_tokens=prompt,
                candidates_tokens=cand,
                config=self._config,
            ),
            by_operation=summary_by_operation,
            items=items,
            pagination=PaginationMeta(
                total=total_files,
                page=page,
                page_size=page_size,
                skip=(page - 1) * page_size,
            ),
        )

    def _usage_from_file(self, file: CvFileModel) -> CvFileGeminiUsageDTO | None:
        block = gemini_usage_from_extraction_report(
            file.extraction_report, config=self._config
        )
        if block is None:
            return None
        totals = block.get('totals')
        calls_raw = block.get('calls') or []
        by_op = _by_operation_dto_from_calls(
            calls_raw if isinstance(calls_raw, list) else [],
            config=self._config,
        )
        status = file.processing_status
        return CvFileGeminiUsageDTO(
            cv_file_id=file.id,
            cv_id=file.cv_id,
            file_name=file.file_name,
            processing_status=status.value if status is not None else None,
            model=block.get('model'),
            recorded_at=block.get('recorded_at'),
            calls=[
                GeminiCallUsageDTO.model_validate(c)
                for c in block.get('calls') or []
            ],
            totals=GeminiUsageTotalsDTO.model_validate(totals)
            if isinstance(totals, dict)
            else None,
            by_operation=by_op,
            timing=block.get('timing'),
        )


def _by_operation_dto_from_calls(
    calls: list[dict[str, Any]],
    *,
    config,
) -> GeminiUsageByOperationDTO:
    view = by_operation_from_calls(calls, config=config)
    return GeminiUsageByOperationDTO(
        cv_profile=_totals_dto(view.get('cv_profile')),
        cv_depth=_totals_dto(view.get('cv_depth')),
    )


def _totals_dto(raw: dict[str, Any] | None) -> GeminiUsageTotalsDTO | None:
    if not isinstance(raw, dict):
        return None
    return GeminiUsageTotalsDTO.model_validate(raw)


def _aggregate_reports_by_operation(
    reports: list[dict[str, Any] | None],
    *,
    config,
) -> GeminiUsageByOperationDTO | None:
    rollups: list[dict[str, dict[str, Any]]] = []
    for report in reports:
        if not report:
            continue
        llm = report.get('llm')
        if not isinstance(llm, dict):
            continue
        calls = llm.get('calls')
        if not isinstance(calls, list) or not calls:
            continue
        rollups.append(rollup_calls_by_operation(calls, config=config))
    if not rollups:
        return None
    merged = finalize_operation_rollups(
        merge_operation_rollups(*rollups),
        config=config,
    )
    return GeminiUsageByOperationDTO(
        cv_profile=_totals_dto(merged.get('cv_profile')),
        cv_depth=_totals_dto(merged.get('cv_depth')),
    )


def _nullable_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _nullable_float(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value), 1)