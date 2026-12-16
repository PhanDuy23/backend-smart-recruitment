from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from shared.presentation.responses import PaginationMeta


class GeminiCallUsageDTO(BaseModel):
    operation: str
    duration_ms: float | None = None
    prompt_tokens: int | None = None
    candidates_tokens: int | None = None
    total_tokens: int | None = None


class GeminiUsageTotalsDTO(BaseModel):
    duration_ms: float | None = None
    prompt_tokens: int | None = None
    candidates_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class GeminiUsageByOperationDTO(BaseModel):
    """Thời gian/token extract profile vs chấm điểm sâu (một file hoặc tổng)."""

    cv_profile: GeminiUsageTotalsDTO | None = None
    cv_depth: GeminiUsageTotalsDTO | None = None


class CvFileGeminiUsageDTO(BaseModel):
    cv_file_id: UUID
    cv_id: UUID
    file_name: str | None = None
    processing_status: str | None = None
    model: str | None = None
    recorded_at: datetime | str | None = None
    calls: list[GeminiCallUsageDTO] = Field(default_factory=list)
    totals: GeminiUsageTotalsDTO | None = None
    by_operation: GeminiUsageByOperationDTO | None = None
    timing: dict | None = None


class CvGeminiUsageSummaryDTO(BaseModel):
    model: str | None = None
    cv_files_with_usage: int = 0
    total_prompt_tokens: int | None = None
    total_candidates_tokens: int | None = None
    total_tokens: int | None = None
    total_duration_ms: float | None = None
    estimated_cost_usd: float | None = None
    by_operation: GeminiUsageByOperationDTO | None = None
    items: list[CvFileGeminiUsageDTO] = Field(
        default_factory=list,
        description='Chi tiết từng lần xử lý CV (theo trang).',
    )
    pagination: PaginationMeta | None = None