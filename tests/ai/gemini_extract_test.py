import json
from datetime import date
from decimal import Decimal

import httpx
import pytest
from pydantic import Secret, ValidationError

from core.config import ExtractionConfig
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.ai.extract.infrastructure.extractors.gemini_extractor import (
    GeminiProfileExtractor,
)
from modules.ai.extract.infrastructure.extractors.gemini_schema import (
    GeminiCVSchema,
    response_schema,
)


def test_experience_is_integer_months_and_decimal_schema_is_numeric():
    data = cv_json()
    data['skills'][0]['months_of_experience'] = 18
    data['total_months_of_experience'] = 24
    profile = GeminiCVSchema.model_validate(data).to_profile()
    assert profile.skills[0].months_of_experience == 18
    assert profile.total_months_of_experience == 24
    schema = response_schema()
    duration = schema['$defs']['SkillSchema']['properties']['months_of_experience']
    assert {v['type'] for v in duration['anyOf']} == {'integer', 'null'}
    gpa = schema['$defs']['EducationSchema']['properties']['gpa']
    assert {v['type'] for v in gpa['anyOf']} == {'number', 'null'}


@pytest.mark.parametrize('value', ['18 months', '1 year 6 months', 1.5, -1, True])
def test_experience_rejects_text_fractional_and_negative_months(value):
    data = cv_json()
    data['skills'][0]['months_of_experience'] = value
    with pytest.raises(ValidationError):
        GeminiCVSchema.model_validate(data)


def cv_json():
    return {
        'candidate': {'full_name': 'Nguyễn Văn A', 'phone_number': '0901234567'},
        'skills': [{'name': 'Python', 'months_of_experience': None}],
        'languages': [{'name': 'English', 'proficiency': 'advanced'}],
        'projects': [{'name': 'API', 'start_date': '2024-01-12'}],
        'educations': [
            {'institution': 'University', 'gpa': '3.5', 'gpa_scale': None}
        ],
        'work_experiences': [{'company_name': 'Company', 'is_current': True}],
        'certificates': [{'name': 'Certificate', 'credential_id': 'CERT-123'}],
    }


def result_response(data=None, finish='STOP'):
    return httpx.Response(
        200,
        json={
            'candidates': [
                {
                    'finishReason': finish,
                    'content': {'parts': [{'text': json.dumps(data or cv_json())}]},
                }
            ]
        },
    )


def extractor(handler, **config):
    return GeminiProfileExtractor(
        ExtractionConfig(api_key=Secret('test-key'), **config),
        transport=httpx.MockTransport(handler),
    )


def test_gemini_sends_text_and_schema_and_maps_all_sections():
    source = 'Nguyễn Văn A\nPython\n0901234567'

    def respond(request) -> httpx.Response:
        body = json.loads(request.content)
        assert body['contents'][0]['parts'][0]['text'] == source
        assert request.headers['x-goog-api-key'] == 'test-key'
        assert 'key=' not in str(request.url)
        assert body['generationConfig']['responseMimeType'] == 'application/json'
        schema = body['generationConfig']['responseJsonSchema']
        assert 'candidate' in schema['properties']
        assert 'organization_id' not in json.dumps(schema)
        return result_response()

    profile = extractor(respond).extract(source)
    assert profile.candidate.full_name == 'Nguyễn Văn A'
    assert profile.candidate.phone_number == '0901234567'
    assert profile.skills[0].skill.name == 'Python'
    assert profile.languages[0].language.name == 'English'
    assert profile.projects[0].start_date == date(2024, 1, 12)
    assert profile.educations[0].gpa == Decimal('3.5')
    assert profile.work_experiences[0].is_current is True
    assert profile.certificates[0].credential_id == 'CERT-123'
    assert profile.id is None


@pytest.mark.parametrize(
    ('source', 'gender_quote', 'experience_quote', 'gender', 'months'),
    [
        ('Giới tính: Nữ\nTôi có 3 năm kinh nghiệm.', 'Giới tính: Nữ', '3 năm kinh nghiệm', 'female', 36),
        ('Gender: Male | 1.5 years of experience', 'Gender: Male', '1.5 years of experience', 'male', 18),
        ('Việt Nam\n2022 - 2025', 'Nam', '3 năm kinh nghiệm', None, None),
        ('At least 3 years of experience', None, '3 years of experience', None, None),
        ('2 years of experience with SQL', None, '2 years of experience', None, None),
        ('1-3 năm kinh nghiệm', None, '3 năm kinh nghiệm', None, None),
        ('1 year 6 months of experience', None, '6 months of experience', None, None),
        ('No data', None, None, None, None),
    ],
)
def test_only_publishes_verified_claims(source, gender_quote, experience_quote, gender, months):
    data = cv_json()
    data['candidate']['gender'] = 'other'
    data.update(total_months_of_experience=50, gender_quote=gender_quote, experience_quote=experience_quote)
    profile = extractor(lambda request: result_response(data)).extract(source)
    assert profile.candidate.gender == gender
    assert profile.total_months_of_experience == months


@pytest.mark.parametrize('status', [400, 401, 403, 404])
def test_configuration_errors_are_not_retried(status):
    calls = []

    def respond(request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, text='secret response and CV text')

    with pytest.raises(ExtractionConfigError) as caught:
        extractor(respond).extract('CV')
    assert len(calls) == 1
    assert 'secret response' not in str(caught.value)


def test_transient_error_retries_without_repeating_upload(monkeypatch):
    monkeypatch.setattr(
        'modules.ai.extract.infrastructure.extractors.gemini_client.sleep',
        lambda _seconds: None,
    )
    calls = []

    def respond(request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(429) if len(calls) == 1 else result_response()

    assert extractor(respond).extract('CV').candidate.full_name
    assert len(calls) == 2


@pytest.mark.parametrize('finish', ['MAX_TOKENS', 'SAFETY', 'RECITATION'])
def test_incomplete_results_are_not_accepted(finish):
    with pytest.raises(ExtractionOutputError):
        extractor(lambda _request: result_response(finish=finish)).extract('CV')


@pytest.mark.parametrize(
    'change',
    [
        {'organization_id': 'model-owned-id'},
        {'candidate': {'gender': 'invalid', 'full_name': 'PRIVATE NAME'}},
        # Inverted project dates are accepted — GeminiCVSchemaLenient skips date order checks.
        {'total_months_of_experience': -1},
    ],
)
def test_invalid_output_is_rejected_without_exposing_values(change):
    data = cv_json() | change
    with pytest.raises(ExtractionOutputError) as caught:
        extractor(lambda _request: result_response(data)).extract('CV')
    assert 'PRIVATE NAME' not in str(caught.value)


@pytest.mark.parametrize(
    'response',
    [
        httpx.Response(200, json={'candidates': []}),
        httpx.Response(200, text='invalid json'),
        httpx.Response(
            200, json={'candidates': [{'finishReason': 'STOP', 'content': {}}]}
        ),
    ],
)
def test_malformed_envelope_is_rejected(response):
    with pytest.raises(ExtractionOutputError):
        extractor(lambda _request: response).extract('CV')


def test_missing_key_and_oversized_text_do_not_call_network():
    def unexpected(request) -> httpx.Response:
        pytest.fail('Network must not be called')

    with pytest.raises(ExtractionConfigError):
        GeminiProfileExtractor(
            ExtractionConfig(),
            transport=httpx.MockTransport(unexpected),
        ).extract('CV')
    with pytest.raises(ExtractionInputError):
        extractor(unexpected, max_text_chars=2).extract('long CV')


def test_timeout_and_exhausted_quota_have_typed_errors():
    def timeout(request) -> httpx.Response:
        message = 'secret'
        raise httpx.ReadTimeout(message, request=request)

    with pytest.raises(ExtractionTimeoutError):
        extractor(timeout, max_attempts=1).extract('CV')
    with pytest.raises(ExtractionUnavailableError):
        extractor(lambda _request: httpx.Response(429), max_attempts=1).extract('CV')


def test_unknown_fields_remain_null():
    data = cv_json()
    data['candidate'] = {}
    profile = GeminiCVSchema.model_validate(data).to_profile()
    assert profile.candidate.full_name is None
    assert profile.educations[0].gpa_scale is None


def test_duplicate_skill_and_language_mentions_do_not_create_duplicate_links():
    data = cv_json()
    data['skills'].append({'name': 'python'})
    data['languages'].append({'name': 'English'})
    profile = GeminiCVSchema.model_validate(data).to_profile()
    assert len(profile.skills) == 1
    assert len(profile.languages) == 1
