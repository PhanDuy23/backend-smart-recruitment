from pathlib import Path
from time import monotonic

from core.config import OcrConfig
from modules.ai.extract.domain.interfaces import TextParserABC
from modules.ai.extract.domain.parsed_cv import OcrReviewRequired, ParsedCV
from modules.ai.extract.infrastructure.parsers.docx_parser import extract_text_from_docx
from modules.ai.extract.infrastructure.parsers.pdf_parser import parse_pdf_document
from modules.ai.senocr.service import SenOcrService


class CVFileParser(TextParserABC):
    def __init__(self, ocr: SenOcrService | None = None) -> None:
        self._ocr = ocr or SenOcrService(OcrConfig())

    def parse(self, file_path: Path) -> str:
        parsed = self.parse_document(file_path)
        if parsed.needs_review:
            raise OcrReviewRequired(parsed)
        return parsed.text

    def parse_document(self, file_path: Path) -> ParsedCV:
        suffix = file_path.suffix.lower()
        if suffix == '.docx':
            return ParsedCV(extract_text_from_docx(file_path))
        if suffix == '.pdf':
            return parse_pdf_document(file_path, self._ocr)
        if suffix in {'.png', '.jpg', '.jpeg', '.webp'}:
            from PIL import Image, ImageOps  # noqa: PLC0415 -- optional OCR dependency

            deadline = monotonic() + self._ocr.config.document_timeout_seconds
            with Image.open(file_path) as source:
                if source.width * source.height > self._ocr.config.max_image_pixels:
                    message = 'Image exceeds OCR pixel limit.'
                    raise ValueError(message)
                if getattr(source, 'n_frames', 1) != 1:
                    message = 'Animated/multi-frame CV images are not supported.'
                    raise ValueError(message)
                image = ImageOps.exif_transpose(source).convert('RGBA')
                background = Image.new('RGBA', image.size, 'white')
                image = Image.alpha_composite(background, image).convert('RGB')
                return self._ocr.recognize_page(image, deadline=deadline)
        message = 'Supported CV formats: PDF, DOCX, PNG, JPG, JPEG, WEBP.'
        raise ValueError(message)
