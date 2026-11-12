"""Prepare regions and return OCR text plus the existing extraction review report."""

from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from core.config import OcrConfig
from core.logger import get_app_logger
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionUnavailableError,
)
from modules.ai.extract.domain.parsed_cv import ParsedCV
from modules.ai.senocr.pipeline import prepare_regions
from modules.ai.senocr.runtime import MODEL_ID, MODEL_REVISION, SenOcrRuntime

logger = get_app_logger('cv.ocr')

if TYPE_CHECKING:
    from PIL.Image import Image


class SenOcrService:
    def __init__(self, config: OcrConfig, runtime: SenOcrRuntime | None = None) -> None:
        self.config = config
        self.runtime = runtime or SenOcrRuntime(config)

    def recognize_page(
        self, image: Image, *, page_number: int = 1, deadline: float | None = None
    ) -> ParsedCV:
        if not self.config.enabled:
            message = 'OCR is disabled. Enable OCR__ENABLED for images/scanned PDFs.'
            raise ExtractionConfigError(message)
        if image.width * image.height > self.config.max_image_pixels:
            message = 'Image exceeds OCR pixel limit.'
            raise ExtractionInputError(message)
        deadline = (
            deadline
            if deadline is not None
            else monotonic() + self.config.document_timeout_seconds
        )
        image = image.convert('RGB')
        if max(image.size) > self.config.max_side:
            from PIL import Image  # noqa: PLC0415 -- optional dependency

            image.thumbnail(
                (self.config.max_side, self.config.max_side), Image.Resampling.LANCZOS
            )
        clean, regions, audit = prepare_regions(image)
        output, entries = [], []
        for region in regions:
            if monotonic() >= deadline:
                entries.append(
                    {
                        'bbox': list(region.bbox),
                        'status': 'incomplete',
                        'stop_reason': 'document_timeout',
                    }
                )
                continue
            try:
                result = self.runtime.recognize(
                    clean.crop(region.bbox), deadline=deadline
                )
            except (ExtractionConfigError, ExtractionUnavailableError):
                raise
            except Exception as error:
                logger.warning(
                    'OCR region inference failed',
                    page=page_number,
                    error_type=type(error).__name__,
                )
                result = {
                    'text': '',
                    'status': 'error',
                    'stop_reason': 'inference_error',
                }
            output.append(result['text'])
            entries.append(
                dict(
                    bbox=list(region.bbox),
                    **{k: v for k, v in result.items() if k != 'text'},
                )
            )
        needs_review = not entries or any(r['status'] != 'completed' for r in entries)
        page = dict(
            page=page_number,
            mode='ocr',
            width=clean.width,
            height=clean.height,
            regions=entries,
            **audit,
        )
        return ParsedCV(
            '\n\n'.join(t for t in output if t),
            {
                'engine': MODEL_ID,
                'revision': MODEL_REVISION,
                'needs_review': needs_review,
                'confidence_available': False,
                'pages': [page],
            },
        )
