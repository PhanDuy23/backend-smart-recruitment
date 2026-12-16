import pytest

from modules.cv.application.cv_attachment_validation import (
    sniff_cv_content,
    validate_cv_attachment_bytes,
)
from modules.email_cv.google_client import GmailOAuthError


def test_sniff_docx_disguised_as_pdf() -> None:
    assert 'DOCX' in sniff_cv_content(b'PK\x03\x04' + b'\x00' * 20)


def test_sniff_plain_text_pdf_name() -> None:
    label = sniff_cv_content(b'not a PDF')
    assert 'văn bản' in label


def test_validate_pdf_rejects_with_detailed_message() -> None:
    with pytest.raises(GmailOAuthError) as error:
        validate_cv_attachment_bytes(b'not a PDF', '.pdf')
    assert error.value.status == 422
    assert 'Phát hiện nội dung' in error.value.detail
    assert '%PDF-' in error.value.detail


def test_validate_accepts_minimal_pdf_header() -> None:
    validate_cv_attachment_bytes(b'%PDF-1.4\n%', '.pdf')


def test_validate_accepts_pdf_after_leading_whitespace_or_bom() -> None:
    validate_cv_attachment_bytes(b' \t\r\n%PDF-1.4', '.pdf')
    validate_cv_attachment_bytes(b'\xef\xbb\xbf%PDF-1.4', '.pdf')