from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.cv.application.services.cv_processing_errors import (
    build_cv_processing_failure_report,
    user_facing_cv_processing_error,
)


def test_config_error_maps_to_vietnamese_api_key_hint() -> None:
    message = user_facing_cv_processing_error(
        step='extract',
        error=ExtractionConfigError(
            'Configure EXTRACTION__API_KEY to use the Gemini extractor.'
        ),
    )
    assert 'API trích xuất AI' in message


def test_pdf_password_uses_friendly_message() -> None:
    message = user_facing_cv_processing_error(
        step='parse',
        error=ValueError('PDF được bảo vệ bằng mật khẩu.'),
    )
    assert 'khóa mật khẩu' in message


def test_gemini_timeout_differs_from_generic_step() -> None:
    timeout = user_facing_cv_processing_error(
        step='extract',
        error=ExtractionTimeoutError('Gemini extraction exceeded its time budget.'),
    )
    generic = user_facing_cv_processing_error(
        step='extract',
        error=RuntimeError('unexpected internal failure'),
    )
    assert 'thời gian' in timeout.lower()
    assert timeout != generic
    assert 'trích xuất' in generic.lower() or 'AI' in generic


def test_unavailable_quota_hint() -> None:
    message = user_facing_cv_processing_error(
        step='extract',
        error=ExtractionUnavailableError(
            'Gemini is temporarily unavailable or its quota is exhausted (HTTP 429).'
        ),
    )
    assert 'hạn mức' in message or 'khả dụng' in message


def test_failure_report_includes_step_and_type() -> None:
    report = build_cv_processing_failure_report(
        step='parse',
        error=ValueError('PDF contains no readable text.'),
    )
    assert report['step'] == 'parse'
    assert report['type'] == 'ValueError'
    assert 'đọc được' in report['message'].lower()