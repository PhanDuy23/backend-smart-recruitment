"""Schema Gemini cho trích xuất CV (responseJsonSchema).

Validation đầy đủ sau khi nhận JSON vẫn dùng `GeminiCVSchemaLenient` trong
`gemini_schema.py`. Schema Pydantic export (`response_schema()`) giữ tham chiếu;
không gửi lên Gemini vì quá nhiều `anyOf`.

Cùng pattern với `jd_extraction._response_json_schema()`.
"""

from __future__ import annotations

from typing import Any, get_args

from modules.ai.extract.domain.cv_profile import CvLevelEnum
from modules.ai.extract.domain.extracted_jd import TechnicalFocus
from modules.ai.extract.infrastructure.extractors.gemini_schema import (
    SKILLS_USED_LIST_MAX,
)

_STR = {'type': 'string'}
_OPTIONAL_STR = {'type': ['string', 'null']}
_DATE = {**_OPTIONAL_STR, 'format': 'date'}
_MONTHS = {'type': ['integer', 'null'], 'minimum': 0}
_NUM = {'type': ['number', 'null'], 'minimum': 0}
_BOOL = {'type': ['boolean', 'null']}
_STR_LIST = {'type': 'array', 'items': _STR}
_SKILLS_USED_LIST = {
    'type': 'array',
    'items': _STR,
    'maxItems': SKILLS_USED_LIST_MAX,
}


def _dated_fields() -> dict[str, Any]:
    return {
        'start_date': _DATE,
        'end_date': _DATE,
    }


def _project_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'name': _OPTIONAL_STR,
            'description': _OPTIONAL_STR,
            'role': _OPTIONAL_STR,
            'team_size': {'type': ['integer', 'null'], 'minimum': 1},
            'responsibilities': _OPTIONAL_STR,
            'achievements': _OPTIONAL_STR,
            'project_url': _OPTIONAL_STR,
            'github_url': _OPTIONAL_STR,
            'domains': _STR_LIST,
            'technical_focus': {
                'type': 'array',
                'items': {'type': 'string', 'enum': list(get_args(TechnicalFocus))},
            },
            'skills_used': _SKILLS_USED_LIST,
            **_dated_fields(),
        },
    }


def _education_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'institution': _OPTIONAL_STR,
            'degree': _OPTIONAL_STR,
            'field_of_study': _OPTIONAL_STR,
            'gpa': _NUM,
            'gpa_scale': _NUM,
            'description': _OPTIONAL_STR,
            **_dated_fields(),
        },
    }


def _work_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'company_name': _OPTIONAL_STR,
            'position': _OPTIONAL_STR,
            'employment_type': {
                'type': 'string',
                'enum': [
                    'FULL_TIME',
                    'PART_TIME',
                    'CONTRACT',
                    'INTERNSHIP',
                    'FREELANCE',
                ],
            },
            'location': _OPTIONAL_STR,
            'is_current': _BOOL,
            'description': _OPTIONAL_STR,
            'responsibilities': _OPTIONAL_STR,
            'achievements': _OPTIONAL_STR,
            'domains': _STR_LIST,
            'technical_focus': {
                'type': 'array',
                'items': {'type': 'string', 'enum': list(get_args(TechnicalFocus))},
            },
            'skills_used': _SKILLS_USED_LIST,
            **_dated_fields(),
        },
    }


def _certificate_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'name': _OPTIONAL_STR,
            'issuing_organization': _OPTIONAL_STR,
            'issue_date': _DATE,
            'expiration_date': _DATE,
            'credential_id': _OPTIONAL_STR,
            'credential_url': _OPTIONAL_STR,
            'description': _OPTIONAL_STR,
        },
    }


def _response_json_schema() -> dict[str, Any]:
    """Gemini chỉ hỗ trợ một số JSON Schema keys — giữ tối giản."""
    return {
        'type': 'object',
        'properties': {
            'title': _OPTIONAL_STR,
            'summary': _OPTIONAL_STR,
            'total_months_of_experience': _MONTHS,
            'experience_quote': _OPTIONAL_STR,
            'gender_quote': _OPTIONAL_STR,
            'level': {'type': 'string', 'enum': list(get_args(CvLevelEnum))},
            'candidate': {
                'type': 'object',
                'properties': {
                    'full_name': _OPTIONAL_STR,
                    'email': _OPTIONAL_STR,
                    'phone_number': _OPTIONAL_STR,
                    'address': _OPTIONAL_STR,
                    'date_of_birth': _DATE,
                    'gender': _OPTIONAL_STR,
                    'linked_in_url': _OPTIONAL_STR,
                    'github_url': _OPTIONAL_STR,
                    'portfolio_url': _OPTIONAL_STR,
                },
            },
            'skills': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'name': _STR,
                        'months_of_experience': _MONTHS,
                        'canonical': _OPTIONAL_STR,
                    },
                    'required': ['name'],
                },
            },
            'languages': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'name': _STR,
                        'code': _OPTIONAL_STR,
                        'proficiency': {
                            'type': 'string',
                            'enum': [
                                'beginner',
                                'elementary',
                                'intermediate',
                                'advanced',
                                'fluent',
                                'native',
                            ],
                        },
                        'certificate': _OPTIONAL_STR,
                    },
                    'required': ['name'],
                },
            },
            'projects': {'type': 'array', 'items': _project_item()},
            'educations': {'type': 'array', 'items': _education_item()},
            'work_experiences': {'type': 'array', 'items': _work_item()},
            'certificates': {'type': 'array', 'items': _certificate_item()},
        },
        'required': [
            'candidate',
            'skills',
            'languages',
            'projects',
            'educations',
            'work_experiences',
            'certificates',
        ],
    }
