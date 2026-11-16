import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

VARIABLES = {
    'candidate_name': 'Tên ứng viên',
    'candidate_email': 'Email ứng viên',
    'candidate_phone': 'Điện thoại ứng viên',
    'position': 'Vị trí ứng tuyển',
    'interview_schedule': 'Thời gian phỏng vấn',
    'interview_mode': 'Hình thức phỏng vấn',
    'interview_location': 'Địa điểm / Link họp',
    'hr_name': 'Tên HR',
    'hr_email': 'Email HR',
    'hr_phone': 'Điện thoại HR',
    'company_name': 'Tên công ty',
    'company_address': 'Địa chỉ công ty',
    'company_phone': 'Điện thoại công ty',
    'company_email': 'Email công ty',
    'company_website': 'Website công ty',
    'company_signature': 'Chữ ký công ty',
}
TOKEN = re.compile(r'\{\{\s*([a-z_]+)\s*\}\}')
MANUAL_VARIABLES = {'interview_schedule', 'interview_mode', 'interview_location'}
FIRST_PRINTABLE = 32
DELETE_CHARACTER = 127


def validate_template(value: str) -> str:
    names = set(TOKEN.findall(value))
    if names - VARIABLES.keys():
        message = 'Biến không được hỗ trợ: ' + ', '.join(
            sorted(names - VARIABLES.keys())
        )
        raise ValueError(message)
    remainder = TOKEN.sub('', value)
    if '{{' in remainder or '}}' in remainder:
        message = (
            'Cú pháp biến không hợp lệ. Dùng {{candidate_name}} hoặc biến được hỗ trợ.'
        )
        raise ValueError(message)
    return value


class SaveEmailTemplate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    kind: Literal['INTERVIEW_INVITATION'] = 'INTERVIEW_INVITATION'
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)
    is_active: bool = True

    @field_validator('subject', 'body')
    @classmethod
    def supported_variables(cls, value: str) -> str:
        return validate_template(value)

    @field_validator('subject')
    @classmethod
    def safe_subject(cls, value: str) -> str:
        if any(
            ord(char) < FIRST_PRINTABLE or ord(char) == DELETE_CHARACTER
            for char in value
        ):
            message = 'Tiêu đề không được chứa ký tự điều khiển.'
            raise ValueError(message)
        return value


def render_template(value: str, variables: dict[str, str | None]) -> str:
    """One-pass substitution only; never evaluate expressions or nested values."""

    def substitute(match: re.Match[str]) -> str:
        name = match.group(1)
        content = variables.get(name)
        if not content and name in MANUAL_VARIABLES:
            return '{{' + name + '}}'
        return content or ''

    return TOKEN.sub(substitute, value)
