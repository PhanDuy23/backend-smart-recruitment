"""Truy vấn token/thời gian Gemini CV từ cv_files.extraction_report."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import Float, Integer, cast, func, select

from core.config import settings
from modules.ai.usage.cost import estimate_cost_usd
from modules.ai.usage.dtos import (
    CvFileGeminiUsageDTO,
    CvGeminiUsageSummaryDTO,
    GeminiCallUsageDTO,
    GeminiUsageTotalsDTO,
)
from modules.ai.usage.report import gemini_usage_from_extraction_report
from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from shared.presentation.responses import PaginationMeta
from modules.recruitment_sessions.service import JdError
from modules.users.domain.entities import User
from modules.users.domain.enums import Role


class GeminiUsageService:
    def __init__(
        self,
        conn: DBConnection,
        extraction_jobs: CvExtractionJobs,
    ) -> None:
        self._conn = conn
        self._jobs = extraction_jobs
        self._config = settings.extraction

    async def cv_file_usage(
        self, actor: User, cv_file_id: UUID
    ) -> CvFileGeminiUsageDTO:
        async with self._conn.async_sessionmaker() as db:
            file, _, _ = await self._jobs.context(db, actor, cv_file_id)
            block = gemini_usage_from_extraction_report(
                file.extraction_report, config=self._config
            )
            usage = self._usage_from_file(file)
            if usage is None:
                raise JdError(
                    404,
                    'Chưa có dữ liệu token/thời gian Gemini cho file CV này.',
                )
            return usage

    async def cv_summary(
        self,
        actor: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> CvGeminiUsageSummaryDTO:
        if actor.role not in (Role.HR_MANAGER, Role.ADMIN):
            raise JdError(403, 'Chỉ HR Manager hoặc Admin được xem tổng hợp usage CV.')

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
            timing=block.get('timing'),
        )


def _nullable_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _nullable_float(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value), 1)