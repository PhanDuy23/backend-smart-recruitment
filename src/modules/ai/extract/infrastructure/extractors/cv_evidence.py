"""Verify model-cited evidence against the source before publishing scalar claims."""
import re
import unicodedata
from decimal import Decimal


def _clean(value: str) -> str:
    return ' '.join(unicodedata.normalize('NFC', value).casefold().split())


_GENDER = re.compile(r'(?:gender|sex|giới tính)\s*[:：-]\s*(female|male|other|nữ|nam|khác)\b')
_GENDERS = {'female': 'female', 'nữ': 'female', 'male': 'male', 'nam': 'male',
            'other': 'other', 'khác': 'other'}
_DURATION = re.compile(
    r'(?<![\w.,+-])(\d{1,3}(?:[.,]\d+)?)\s*'
    r'(years?|months?|năm|tháng)\s+'
    r'(?:(?:of\s+)?(?:(?:professional|work|industry|commercial|overall|total)\s+)?experience|kinh nghiệm)\b'
)
_SPECIALIZED = re.compile(r'\s+(?:in|with|using|về|với|dùng|sử dụng|lập trình)\s+')


def supported_gender(source: str, quote: str | None) -> str | None:
    snippet = _clean(quote or '')
    if not snippet:
        return None
    for line in re.split(r'[\r\n|;]', source):
        field = _clean(line)
        match = _GENDER.fullmatch(field)
        if match and field in snippet and snippet in _clean(source):
            return _GENDERS[match[1]]
    return None


def supported_months(source: str, quote: str | None) -> int | None:
    snippet = _clean(quote or '')
    text = _clean(source)
    if not snippet or snippet not in text:
        return None
    offset = text.index(snippet)
    matches = list(_DURATION.finditer(snippet))
    if len(matches) != 1:
        return None
    m = matches[0]
    before, after = text[:offset + m.start()], text[offset + m.end():]
    if re.search(
        r'(?:[-–+.,\d]|\b(?:at least|up to|over|more than|less than|not|hơn|ít nhất|tối thiểu|'
        r'yêu cầu|requires?|years?|năm|to|đến|under|gần|khoảng|chưa đủ|dưới))\s*$',
        before,
    ):
        return None
    if _SPECIALIZED.match(after) or re.match(r'\s+(?:required|needed)\b', after):
        return None
    value = Decimal(m[1].replace(',', '.')) * (12 if m[2] in {'year', 'years', 'năm'} else 1)
    return int(value) if value == value.to_integral_value() else None
