"""User-facing CV processing error messages (Vietnamese), mapped from exceptions."""

from __future__ import annotations

from typing import Any

from modules.cv.application.services.cv_processing_state import ERROR_REASON_MAX_LEN

from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)

_STEP_FALLBACKS: dict[str, str] = {
    'create_parse_source': (
        'Không chuẩn bị được file để xử lý. Hãy thử upload lại.'
    ),
    'parse': (
        'Không đọc được nội dung file CV. Kiểm tra file PDF/DOCX/ảnh hợp lệ và thử lại.'
    ),
    'save_extracted_text': (
        'Không lưu được văn bản đã đọc từ CV. Hãy thử upload lại.'
    ),
    'extract': (
        'Không trích xuất được thông tin ứng viên bằng AI. Thử lại sau vài phút.'
    ),
    'enrich_profile': 'Không xử lý được dữ liệu CV sau trích xuất. Hãy thử lại.',
    'map_extracted_profile': 'Không chuyển đổi được dữ liệu CV. Hãy thử lại.',
    'save_cv_detail': (
        'Không lưu được hồ sơ CV vào hệ thống. Hãy thử lại hoặc liên hệ hỗ trợ.'
    ),
    'embed': 'Không cập nhật được trạng thái xử lý CV. Hãy thử lại.',
    'extraction_job': (
        'Không xử lý được CV (quyền truy cập, lưu trữ hoặc cấu hình). '
        'Kiểm tra file và thử lại.'
    ),
}

_DEFAULT_FALLBACK = (
    'Xử lý CV thất bại. Hãy thử lại; nếu vẫn lỗi, liên hệ quản trị viên.'
)

# (substrings in lower(raw), user message) — first match wins
_RAW_HINTS: list[tuple[tuple[str, ...], str]] = [
    (
        ('pdf được bảo vệ', 'password', 'needs_pass'),
        'PDF được khóa mật khẩu. Hãy gửi bản không khóa hoặc xuất lại PDF.',
    ),
    (
        ('no readable text', 'contains no readable'),
        'Không đọc được chữ trong file CV. Thử PDF có lớp văn bản, DOCX, hoặc ảnh rõ nét.',
    ),
    (
        ('exceeds the configured ocr page', 'page limit'),
        'PDF vượt quá số trang cho phép. Hãy rút gọn hoặc tách file.',
    ),
    (
        ('exceeds ocr pixel', 'pixel limit'),
        'Ảnh CV quá lớn. Hãy giảm độ phân giải hoặc dùng PDF/DOCX.',
    ),
    (
        ('ocr is disabled',),
        'Hệ thống chưa bật OCR cho file scan/ảnh. Liên hệ quản trị viên.',
    ),
    (
        ('ocr__model_dir', 'senocr', 'cannot load senocr'),
        'Hệ thống chưa cấu hình model OCR. Liên hệ quản trị viên.',
    ),
    (
        ('ocr is busy',),
        'OCR đang bận. Đợi vài phút rồi thử trích xuất lại.',
    ),
    (
        ('animated/multi-frame',),
        'Ảnh động không được hỗ trợ. Hãy dùng PNG/JPG hoặc PDF.',
    ),
    (
        ('supported cv formats',),
        'Định dạng file không được hỗ trợ. Chỉ PDF, DOCX, PNG, JPG, JPEG, WEBP.',
    ),
    (
        ('extraction__api_key', 'configure extraction'),
        'Hệ thống chưa cấu hình API trích xuất AI. Liên hệ quản trị viên.',
    ),
    (
        ('quota', 'http 429'),
        'Dịch vụ AI tạm hết hạn mức. Thử lại sau vài phút.',
    ),
    (
        ('temporarily unavailable', 'http 503', 'http 502', 'http 504'),
        'Dịch vụ AI tạm thời không khả dụng. Thử lại sau.',
    ),
    (
        ('time budget', 'timed out', 'timeout'),
        'Trích xuất AI quá thời gian cho phép. Thử lại với file nhỏ hơn hoặc sau ít phút.',
    ),
    (
        ('gemini extraction is busy',),
        'Hệ thống AI đang xử lý nhiều yêu cầu. Thử lại sau.',
    ),
    (
        ('blocked or truncated', 'no complete result'),
        'AI không trả về kết quả đầy đủ. Thử upload lại hoặc dùng file CV khác.',
    ),
    (
        ('uploaded cv file no longer exists',),
        'File CV không còn trên hệ thống. Hãy upload lại.',
    ),
    (
        ('requesting user is no longer active',),
        'Tài khoản thực hiện trích xuất không còn hợp lệ.',
    ),
    (
        ('extraction request was replaced',),
        'Yêu cầu trích xuất đã bị thay thế. Thử chạy lại thao tác.',
    ),
    (
        ('candidate no longer exists',),
        'Hồ sơ ứng viên không còn tồn tại.',
    ),
]


def _clamp(message: str) -> str:
    text = ' '.join(message.split())
    if len(text) > ERROR_REASON_MAX_LEN:
        return text[: ERROR_REASON_MAX_LEN - 3] + '...'
    return text


def _match_raw_hints(raw: str) -> str | None:
    lower = raw.lower()
    for needles, message in _RAW_HINTS:
        if any(needle in lower for needle in needles):
            return message
    return None


def _from_extraction_type(error: ExtractionError, raw: str) -> str:
    if isinstance(error, ExtractionConfigError):
        hinted = _match_raw_hints(raw)
        if hinted:
            return hinted
        return (
            'Cấu hình trích xuất AI chưa đúng. Liên hệ quản trị viên '
            '(API key, model).'
        )
    if isinstance(error, ExtractionInputError):
        hinted = _match_raw_hints(raw)
        return hinted or (
            'File CV không phù hợp để xử lý (rỗng, quá lớn hoặc không đọc được).'
        )
    if isinstance(error, ExtractionUnavailableError):
        hinted = _match_raw_hints(raw)
        return hinted or 'Dịch vụ AI tạm thời không khả dụng. Thử lại sau.'
    if isinstance(error, ExtractionTimeoutError):
        hinted = _match_raw_hints(raw)
        return hinted or 'Trích xuất AI quá thời gian. Thử lại sau.'
    if isinstance(error, ExtractionOutputError):
        hinted = _match_raw_hints(raw)
        return hinted or (
            'AI không tạo được dữ liệu CV hợp lệ. Thử upload file khác.'
        )
    hinted = _match_raw_hints(raw)
    return hinted or 'Lỗi trích xuất CV. Hãy thử lại.'


def user_facing_cv_processing_error(*, step: str, error: BaseException) -> str:
    raw = str(error).strip()

    hinted = _match_raw_hints(raw) if raw else None
    if hinted:
        return _clamp(hinted)

    if isinstance(error, ExtractionError):
        return _clamp(_from_extraction_type(error, raw))

    if type(error).__name__ in ('CvExtractionError', 'CvPersistenceError') and raw:
        # Short, non-stack messages from our code — localize a few known ones
        localized = _match_raw_hints(raw)
        if localized:
            return _clamp(localized)
        if len(raw) <= 240 and '\n' not in raw and 'Traceback' not in raw:
            return _clamp(raw)

    if step in _STEP_FALLBACKS:
        return _clamp(_STEP_FALLBACKS[step])

    return _clamp(_DEFAULT_FALLBACK)


def build_cv_processing_failure_report(
    *,
    step: str,
    error: BaseException,
) -> dict[str, Any]:
    message = user_facing_cv_processing_error(step=step, error=error)
    return {
        'step': step,
        'type': type(error).__name__,
        'message': message,
    }