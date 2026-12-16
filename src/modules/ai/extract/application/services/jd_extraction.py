"""JdExtractionService — gọi Gemini trích xuất ExtractedJdData từ JD thô.

Dùng GeminiClient dùng chung (cùng retry policy với CV extraction).
Xem docs/jd-v2/auto-fill-extraction.md.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import Any, get_args

from pydantic import ValidationError

from core.config import ExtractionConfig, settings
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
)
from modules.ai.extract.domain.extracted_jd import (
    ExtractedJdData,
    LanguageMinLevel,
    TechnicalFocus,
)
from modules.ai.extract.infrastructure.extractors.gemini_client import GeminiClient

_PROMPT_FILE = (
    Path(__file__).resolve().parents[2] / 'system-prompt' / 'system prompt jd.md'
)


@lru_cache(maxsize=1)
def _load_system_prompt() -> str:
    """Read the JD extraction prompt from the repo file once per process."""
    try:
        return _PROMPT_FILE.read_text(encoding='utf-8').strip()
    except FileNotFoundError as error:
        message = f'JD extraction system prompt not found: {_PROMPT_FILE}'
        raise ExtractionConfigError(message) from error


def _response_json_schema() -> dict[str, Any]:
    """Gemini chỉ hỗ trợ một số JSON Schema keys — giữ tối giản."""
    skill_name = {'type': 'string'}
    technical_focus_enum = {'type': 'string', 'enum': list(get_args(TechnicalFocus))}
    min_level_enum = {'type': 'string', 'enum': list(get_args(LanguageMinLevel))}
    return {
        'type': 'object',
        'properties': {
            'role': {'type': 'string'},
            'level': {
                'type': 'string',
                'enum': ['Intern', 'Fresher', 'Junior', 'Middle', 'Senior', 'Lead'],
            },
            'workplace': {
                'type': 'object',
                'properties': {
                    'employment_type': {
                        'type': 'string',
                        'enum': [
                            'FULL_TIME', 'PART_TIME',
                            'INTERNSHIP', 'CONTRACT', 'FREELANCE',
                        ],
                    },
                    'work_mode': {
                        'type': 'string',
                        'enum': ['ONSITE', 'HYBRID', 'REMOTE'],
                    },
                    'work_location': {'type': 'string'},
                },
            },
            'experience_range': {
                'type': 'object',
                'properties': {
                    'min_experience_months': {'type': 'integer', 'minimum': 0},
                    'max_experience_months': {'type': 'integer', 'minimum': 0},
                },
            },
            'skills_config': {
                'type': 'object',
                'properties': {
                    'must_have_skills': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'name': skill_name,
                                'canonical': {'type': 'string'},
                                'min_proficiency': {
                                    'type': 'string',
                                    'enum': ['basic', 'working', 'strong'],
                                },
                            },
                            'required': ['name'],
                        },
                    },
                    'nice_to_have_skills': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'name': skill_name,
                                'canonical': {'type': 'string'},
                            },
                            'required': ['name'],
                        },
                    },
                    'skill_or_groups': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'group_name': {'type': 'string'},
                                'min_match': {'type': 'integer', 'minimum': 1},
                                'options': {
                                    'type': 'array',
                                    'items': {
                                        'type': 'array',
                                        'items': {'type': 'string'},
                                    },
                                },
                            },
                            'required': ['group_name', 'options'],
                        },
                    },
                },
            },
            'domains': {'type': 'array', 'items': {'type': 'string'}},
            'technical_focus': {
                'type': 'array',
                'items': technical_focus_enum,
            },
            'education': {
                'type': 'object',
                'properties': {
                    'required_degree': {
                        'type': 'string',
                        'enum': ['none', 'college', 'bachelor', 'master', 'phd'],
                    },
                    'preferred_majors': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'is_strict': {'type': 'boolean'},
                },
            },
            'languages': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'language': {'type': 'string'},
                        'requirement_type': {
                            'type': 'string',
                            'enum': [
                                'required', 'preferred_communication',
                                'preferred_reading', 'none',
                            ],
                        },
                        'min_level': min_level_enum,
                    },
                    'required': ['language', 'requirement_type'],
                },
            },
            'certifications': {
                'type': 'object',
                'properties': {
                    'required': {'type': 'array', 'items': {'type': 'string'}},
                    'preferred': {'type': 'array', 'items': {'type': 'string'}},
                },
            },
        },
        'required': ['role'],
    }


class JdExtractionService:
    """Trích xuất cấu trúc JD từ description thô bằng Gemini."""

    def __init__(self, config: ExtractionConfig | None = None) -> None:
        self._config = config or settings.extraction
        self._client = GeminiClient(self._config)

    async def extract(self, description: str) -> ExtractedJdData:
        """Raise ExtractionError subclass khi fail; không trả partial data."""
        if not description.strip() or len(description) > self._config.max_text_chars:
            raise ExtractionInputError('JD description is empty or too long.')
        generated = await asyncio.to_thread(
            self._client.generate,
            system_prompt=_load_system_prompt(),
            user_text=description,
            response_schema=_response_json_schema(),
        )
        try:
            return ExtractedJdData.model_validate_json(generated.text)
        except ValidationError as error:
            failure = ExtractionOutputError(
                'Gemini returned invalid JD data; the result was not saved.'
            )
            failure.diagnostics = [
                {
                    'field': list(item['loc']),
                    'type': item['type'],
                    'message': item['msg'],
                }
                for item in error.errors(
                    include_input=False,
                    include_context=False,
                    include_url=False,
                )
            ]
            raise failure from None

