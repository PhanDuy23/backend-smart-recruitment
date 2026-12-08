"""Schema Gemini CV tối giản — không vượt giới hạn structured output."""

import json

from modules.ai.extract.application.services.cv_extraction import (
    _response_json_schema,
)
from modules.ai.extract.infrastructure.extractors.gemini_schema import response_schema
from tests.ai.gemini_extract_test import cv_json


def _count_key(schema: dict, key: str) -> int:
    total = 0

    def walk(node: object) -> None:
        nonlocal total
        if isinstance(node, dict):
            if key in node:
                total += 1
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    return total


def test_minimal_schema_has_no_anyof_or_ref():
    schema = _response_json_schema()
    assert _count_key(schema, 'anyOf') == 0
    assert _count_key(schema, '$ref') == 0


def test_minimal_schema_is_smaller_than_pydantic_export():
    minimal = json.dumps(_response_json_schema())
    legacy = json.dumps(response_schema())
    assert len(minimal) < len(legacy)


def test_cv_json_matches_minimal_required_sections():
    schema = _response_json_schema()
    for key in schema['required']:
        assert key in cv_json()