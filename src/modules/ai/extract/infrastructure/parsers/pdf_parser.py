from math import sqrt
from pathlib import Path
from time import monotonic

import pymupdf

from core.config import OcrConfig
from modules.ai.extract.domain.parsed_cv import OcrReviewRequired, ParsedCV
from modules.ai.senocr.runtime import MODEL_ID, MODEL_REVISION
from modules.ai.senocr.service import SenOcrService

_RASTER_DOMINANT_COVERAGE = 0.5
_SPARSE_NATIVE_CHARACTERS = 200


def parse_pdf_document(file_path: Path | str, ocr: SenOcrService) -> ParsedCV:
    """Read native text per page; OCR scanned/near-empty raster pages in order."""
    texts, pages = [], []
    used_ocr = needs_review = False
    deadline = monotonic() + ocr.config.document_timeout_seconds
    with pymupdf.open(file_path) as document:
        if document.needs_pass:
            message = 'PDF được bảo vệ bằng mật khẩu.'
            raise ValueError(message)
        if len(document) > ocr.config.max_pages:
            message = 'PDF exceeds the configured OCR page limit.'
            raise ValueError(message)
        for number, page in enumerate(document, 1):
            text = page.get_text('text', sort=True).strip()
            area = page.rect.width * page.rect.height
            coverage = (
                max(
                    (
                        abs((pymupdf.Rect(item['bbox']) & page.rect).get_area()) / area
                        for item in page.get_image_info()
                    ),
                    default=0,
                )
                if area > 0
                else 0
            )
            characters = sum(char.isalnum() for char in text)
            native = characters > 0 and not (
                coverage >= _RASTER_DOMINANT_COVERAGE
                and characters < _SPARSE_NATIVE_CHARACTERS
            )
            if native:
                texts.append(text)
                pages.append({'page': number, 'mode': 'native_text'})
                continue
            if not text and not page.get_images() and not page.get_drawings():
                pages.append({'page': number, 'mode': 'blank'})
                continue
            used_ocr = True
            if monotonic() >= deadline:
                needs_review = True
                pages.append(
                    {
                        'page': number,
                        'mode': 'ocr',
                        'status': 'incomplete',
                        'stop_reason': 'document_timeout',
                    }
                )
                continue
            if area <= 0:
                message = 'PDF contains an invalid page size.'
                raise ValueError(message)
            scale = min(
                ocr.config.pdf_dpi / 72,
                ocr.config.max_side / max(page.rect.width, page.rect.height),
                sqrt(ocr.config.max_image_pixels * 0.99 / area),
            )
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale),
                colorspace=pymupdf.csRGB,
                alpha=False,
            )
            from PIL import Image  # noqa: PLC0415 -- optional dependency

            image = Image.frombytes(
                'RGB', (pixmap.width, pixmap.height), pixmap.samples
            )
            parsed = ocr.recognize_page(image, page_number=number, deadline=deadline)
            texts.append(parsed.text)
            pages.extend(parsed.ocr_report['pages'])
            needs_review |= parsed.needs_review
    text = '\n\n'.join(t for t in texts if t.strip())
    if not text and not used_ocr:
        message = 'PDF contains no readable text.'
        raise ValueError(message)
    report = (
        {
            'engine': MODEL_ID,
            'revision': MODEL_REVISION,
            'needs_review': needs_review,
            'confidence_available': False,
            'pages': pages,
        }
        if used_ocr
        else None
    )
    return ParsedCV(text, report)


def extract_text_from_pdf(file_path: Path | str) -> str:
    parsed = parse_pdf_document(file_path, SenOcrService(OcrConfig()))
    if parsed.needs_review:
        raise OcrReviewRequired(parsed)
    return parsed.text
