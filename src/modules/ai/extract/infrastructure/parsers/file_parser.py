from pathlib import Path

from modules.ai.extract.domain.interfaces import TextParserABC
from modules.ai.extract.infrastructure.parsers.docx_parser import extract_text_from_docx
from modules.ai.extract.infrastructure.parsers.pdf_parser import extract_text_from_pdf


class CVFileParser(TextParserABC):
    def parse(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()
        if suffix == '.docx':
            return extract_text_from_docx(file_path)
        if suffix == '.pdf':
            return extract_text_from_pdf(file_path)
        message = 'Chỉ hỗ trợ file .docx và .pdf.'
        raise ValueError(message)
