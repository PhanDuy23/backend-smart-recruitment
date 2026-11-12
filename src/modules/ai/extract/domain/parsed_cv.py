from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ParsedCV:
    text: str
    ocr_report: dict[str, Any] | None = None

    @property
    def needs_review(self) -> bool:
        return bool(self.ocr_report and self.ocr_report.get('needs_review'))


class OcrReviewRequired(ValueError):
    def __init__(self, parsed: ParsedCV):
        super().__init__('OCR text requires HR review before profile extraction.')
        self.parsed = parsed
