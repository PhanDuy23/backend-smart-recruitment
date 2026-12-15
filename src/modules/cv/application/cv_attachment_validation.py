"""Validate CV attachment bytes (manual upload and Gmail sync)."""

import io
import zipfile

from modules.email_cv.google_client import GmailOAuthError

_PDF_MAGIC = b'%PDF-'


def _magic_hex(content: bytes, max_len: int = 8) -> str:
    if not content:
        return '(rỗng)'
    return content[:max_len].hex(' ')


def sniff_cv_content(content: bytes) -> str:
    """Human-readable guess of file content for error messages."""
    if not content:
        return 'file rỗng (0 byte)'
    if content.startswith(_PDF_MAGIC):
        return 'PDF hợp lệ'
    head = content[:512]
    if head.startswith(b'PK\x03\x04'):
        return (
            'ZIP / DOCX (Office Open XML) — thường là file Word đổi nhầm đuôi .pdf'
        )
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'ảnh PNG'
    if head[:3] == b'\xff\xd8\xff':
        return 'ảnh JPEG'
    if len(head) >= 12 and head.startswith(b'RIFF') and head[8:12] == b'WEBP':
        return 'ảnh WEBP'
    stripped = content.lstrip(b'\xef\xbb\xbf \t\r\n\0')
    if stripped.startswith(_PDF_MAGIC):
        return (
            'PDF nhưng có byte thừa ở đầu (BOM/khoảng trắng); '
            'hãy xuất lại PDF hoặc dùng bản gốc'
        )
    sample = head.lstrip()
    if sample.startswith((b'<!DOCTYPE', b'<html', b'<?xml', b'<HTML')):
        return 'HTML/XML (trang web hoặc preview, không phải PDF)'
    text_sample = content[:80]
    try:
        decoded = text_sample.decode('utf-8')
    except UnicodeDecodeError:
        decoded = None
    if decoded is not None and decoded.isprintable():
        preview = decoded[:48].replace('\r', ' ').replace('\n', ' ')
        return f'văn bản thuần (bắt đầu: {preview!r})'
    return f'không nhận dạng được (byte đầu: {_magic_hex(content)})'


def validate_cv_attachment_bytes(content: bytes, suffix: str) -> None:
    if not content:
        raise GmailOAuthError(
            'File CV rỗng (0 byte). Chọn lại file hoặc kiểm tra upload từ trình duyệt.',
            422,
        )
    if suffix == '.pdf':
        if not content.startswith(_PDF_MAGIC):
            detected = sniff_cv_content(content)
            raise GmailOAuthError(
                'Tệp có đuôi .pdf nhưng không phải PDF hợp lệ (thiếu header %PDF-). '
                f'Phát hiện nội dung: {detected}. '
                'Xuất lại bằng Save/Print as PDF, hoặc upload Word với đuôi .docx.',
                422,
            )
        return
    if suffix == '.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as document:
                if not {'[Content_Types].xml', 'word/document.xml'} <= set(
                    document.namelist()
                ):
                    raise ValueError('missing Word parts')
        except (zipfile.BadZipFile, ValueError) as error:
            detected = sniff_cv_content(content)
            raise GmailOAuthError(
                'Tệp có đuôi .docx nhưng không phải tài liệu Word hợp lệ '
                '(ZIP OpenXML thiếu word/document.xml). '
                f'Phát hiện nội dung: {detected}. '
                'Lưu lại từ Microsoft Word/Google Docs dạng .docx.',
                422,
            ) from error
        return
    if suffix in {'.png', '.jpg', '.jpeg', '.webp'}:
        from PIL import Image

        try:
            with Image.open(io.BytesIO(content)) as image:
                expected = {
                    '.png': 'PNG',
                    '.jpg': 'JPEG',
                    '.jpeg': 'JPEG',
                    '.webp': 'WEBP',
                }[suffix]
                if image.format != expected:
                    raise ValueError(
                        f'image format {image.format!r} does not match extension {suffix}'
                    )
                image.verify()
        except (
            OSError,
            ValueError,
            SyntaxError,
            Image.DecompressionBombError,
        ) as error:
            detected = sniff_cv_content(content)
            hint = str(error) if str(error) else type(error).__name__
            raise GmailOAuthError(
                f'Tệp ảnh {suffix} không hợp lệ hoặc nội dung không khớp đuôi file. '
                f'Phát hiện: {detected}. Chi tiết: {hint}.',
                422,
            ) from error