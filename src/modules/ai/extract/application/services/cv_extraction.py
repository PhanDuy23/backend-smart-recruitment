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
_INT = {'type': 'integer'}
_NUM = {'type': 'number'}
_BOOL = {'type': 'boolean'}
_STR_LIST = {'type': 'array', 'items': _STR}
_SKILLS_USED_LIST = {
    'type': 'array',
    'items': _STR,
    'maxItems': SKILLS_USED_LIST_MAX,
}


def _dated_fields() -> dict[str, Any]:
    return {
        'start_date': _STR,
        'end_date': _STR,
    }


def _project_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'name': _STR,
            'description': _STR,
            'role': _STR,
            'team_size': _INT,
            'responsibilities': _STR,
            'achievements': _STR,
            'project_url': _STR,
            'github_url': _STR,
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
            'institution': _STR,
            'degree': _STR,
            'field_of_study': _STR,
            'gpa': _NUM,
            'gpa_scale': _NUM,
            'description': _STR,
            **_dated_fields(),
        },
    }


def _work_item() -> dict[str, Any]:
    return {
        'type': 'object',
        'properties': {
            'company_name': _STR,
            'position': _STR,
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
            'location': _STR,
            'is_current': _BOOL,
            'description': _STR,
            'responsibilities': _STR,
            'achievements': _STR,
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
            'name': _STR,
            'issuing_organization': _STR,
            'issue_date': _STR,
            'expiration_date': _STR,
            'credential_id': _STR,
            'credential_url': _STR,
            'description': _STR,
        },
    }


def _response_json_schema() -> dict[str, Any]:
    """Gemini chỉ hỗ trợ một số JSON Schema keys — giữ tối giản."""
    return {
        'type': 'object',
        'properties': {
            'title': _STR,
            'summary': _STR,
            'total_months_of_experience': _INT,
            'level': {'type': 'string', 'enum': list(get_args(CvLevelEnum))},
            'candidate': {
                'type': 'object',
                'properties': {
                    'full_name': _STR,
                    'email': _STR,
                    'phone_number': _STR,
                    'address': _STR,
                    'date_of_birth': _STR,
                    'gender': {
                        'type': 'string',
                        'enum': ['male', 'female', 'other'],
                    },
                    'linked_in_url': _STR,
                    'github_url': _STR,
                    'portfolio_url': _STR,
                },
            },
            'skills': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'name': _STR,
                        'months_of_experience': _INT,
                        'canonical': _STR,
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
                        'code': _STR,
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
                        'certificate': _STR,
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