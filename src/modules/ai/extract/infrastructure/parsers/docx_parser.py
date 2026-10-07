from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml.ns import qn


def _read_xml_text(element: Any) -> list[str]:  # noqa: C901
    """Đọc đoạn văn, bảng và hộp văn bản theo thứ tự XML, tránh đọc trùng."""
    lines = []
    current = []

    def flush() -> None:
        text = ''.join(current).strip()
        if text:
            lines.append(text)
        current.clear()

    def visit(node: Any) -> None:
        # Word có thể lưu cùng một đối tượng ở cả nhánh Choice và Fallback.
        # Chỉ đọc một nhánh để tránh lấy nội dung hai lần.
        if (
            node.tag
            == '{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent'
        ):
            choices = list(node)
            if choices:
                visit(choices[0])
            return

        if node.tag == qn('w:p'):
            flush()
            for child in node:
                visit(child)
            flush()
        elif node.tag == qn('w:t'):
            current.append(node.text or '')
        elif node.tag == qn('w:tab'):
            current.append('\t')
        elif node.tag in (qn('w:br'), qn('w:cr')):
            current.append('\n')
        elif node.tag in (qn('w:del'), qn('w:moveFrom')):
            # Bỏ qua văn bản đã xóa hoặc vị trí cũ của văn bản được di chuyển
            # khi Word bật tính năng theo dõi thay đổi.
            return
        else:
            for child in node:
                visit(child)

    visit(element)
    flush()
    return lines


def extract_text_from_docx(file_path: Path | str) -> str:
    """Lấy văn bản trong DOCX; chữ nằm trong ảnh cần được xử lý bằng OCR."""
    document = Document(file_path)
    paragraphs = []
    seen_parts = set()

    def read_part(part: Any) -> None:
        if part.partname not in seen_parts:
            seen_parts.add(part.partname)
            paragraphs.extend(_read_xml_text(part.element))

    # Đọc phần đầu trang có sẵn, không tạo thêm phần chưa tồn tại.
    for relationship in document.part.rels.values():
        if not relationship.is_external and relationship.reltype.endswith('/header'):
            read_part(relationship.target_part)

    # Đọc thân tài liệu, bao gồm đoạn văn, bảng và hộp văn bản.
    paragraphs.extend(_read_xml_text(document.element.body))

    # Đọc phần chân trang có sẵn.
    for relationship in document.part.rels.values():
        if not relationship.is_external and relationship.reltype.endswith('/footer'):
            read_part(relationship.target_part)

    return '\n'.join(paragraphs)
