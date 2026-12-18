"""Schema Gemini CV tối giản — không vượt giới hạn structured output."""

import json
import pytest
from pydantic import ValidationError

from modules.ai.extract.application.services.cv_extraction import (
    _response_json_schema,
)
from modules.ai.extract.infrastructure.extractors.gemini_schema import response_schema
from modules.ai.extract.infrastructure.extractors.gemini_schema import WorkSchemaLenient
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


def test_missing_attributes_can_be_null_in_the_generation_contract():
    sections = _response_json_schema()['properties']
    for key in ('date_of_birth', 'linked_in_url', 'github_url'):
        assert 'null' in sections['candidate']['properties'][key]['type']
    project = sections['projects']['items']['properties']
    assert project['team_size'] == {'type': ['integer', 'null'], 'minimum': 1}
    assert 'null' in sections['work_experiences']['items']['properties']['end_date']['type']
    assert sections['skills']['items']['properties']['name']['type'] == 'string'


def test_current_work_accepts_only_an_open_ended_period():
    assert WorkSchemaLenient(is_current=True, end_date=None).end_date is None
    with pytest.raises(ValidationError, match='Current employment'):
        WorkSchemaLenient(is_current=True, end_date='2024-01-01')
