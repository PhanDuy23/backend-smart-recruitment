"""Persistence port used only by the AI extraction pipeline."""

from typing import Protocol

from simple_result import Result

from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailResult,
)


class ExtractionDetailWriter(Protocol):
    async def handle(
        self, command: UpsertCvDetailCommand
    ) -> Result[UpsertCvDetailResult, Exception]: ...
