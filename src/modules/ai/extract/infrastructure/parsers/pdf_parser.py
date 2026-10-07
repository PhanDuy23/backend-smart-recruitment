from pathlib import Path

import pymupdf


def extract_text_from_pdf(file_path: Path | str) -> str:
    """Đọc văn bản có sẵn trong PDF; chưa xử lý trang chỉ chứa ảnh."""
    page_texts = []

    with pymupdf.open(file_path) as document:
        if document.needs_pass:
            message = 'PDF được bảo vệ bằng mật khẩu.'
            raise ValueError(message)

        for page in document:
            # sort=True sắp xếp chữ theo vị trí trên trang để dễ đọc hơn.
            text = page.get_text('text', sort=True).strip()
            if text:
                page_texts.append(text)

    raw_text = '\n\n'.join(page_texts)
    if not raw_text:
        message = 'PDF không có văn bản đọc được; có thể cần OCR.'
        raise ValueError(message)
    return raw_text
