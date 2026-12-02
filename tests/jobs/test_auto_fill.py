"""Unit tests cho auto_fill JD — mapping ExtractedJdData → JdResponse.

Dùng stub extractor, không gọi Gemini/DB thật.
Xem docs/jd-v2/auto-fill-extraction.md.
"""

from uuid import uuid4

import pytest

from modules.ai.extract.domain.exceptions import ExtractionOutputError
from modules.ai.extract.domain.extracted_jd import (
    ExtractedEducation,
    ExtractedExperienceRange,
    ExtractedJdData,
    ExtractedLanguage,
    ExtractedMustHaveSkill,
    ExtractedNiceToHaveSkill,
    ExtractedSkills,
    ExtractedWorkplace,
)
from modules.job_description.dtos import AutoFillJdRequest
from modules.job_description.errors import JdDomainError
from modules.job_description.services.hm_service import HiringManagerJdService


class StubJdExtractor:
    def __init__(self, data: ExtractedJdData | Exception) -> None:
        self.data = data

    async def extract(self, description: str) -> ExtractedJdData:
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


def _extracted() -> ExtractedJdData:
    return ExtractedJdData(
        role='Backend Developer',
        level='Middle',
        workplace=ExtractedWorkplace(
            employment_type='FULL_TIME',
            work_mode='HYBRID',
            work_location='TP.HCM',
        ),
        experience_range=ExtractedExperienceRange(
            min_experience_months=24,
            max_experience_months=48,
        ),
        skills_config=ExtractedSkills(
            must_have_skills=[
                ExtractedMustHaveSkill(
                    name='Python', canonical='python', min_proficiency='strong'
                ),
                ExtractedMustHaveSkill(
                    name='PostgreSQL', min_proficiency='working'
                ),
                # Synonym table phải thắng cả canonical sai của LLM
                ExtractedMustHaveSkill(
                    name='Go', canonical='go', min_proficiency='working'
                ),
                # Không có synonym entry → giữ canonical của LLM
                ExtractedMustHaveSkill(
                    name='Django REST Framework',
                    canonical='django_rest_framework',
                    min_proficiency='working',
                ),
            ],
            nice_to_have_skills=[
                ExtractedNiceToHaveSkill(name='Docker', canonical='docker'),
            ],
        ),
        domains=['Fintech'],
        technical_focus=['api_design', 'message_queue', 'cloud_infrastructure'],
        education=ExtractedEducation(
            required_degree='bachelor',
            preferred_majors=['Software Engineering'],
            is_strict=False,
        ),
        languages=[
            ExtractedLanguage(
                language='English',
                requirement_type='preferred_reading',
                min_level='intermediate',
            )
        ],
    )


def _service(data: ExtractedJdData | Exception) -> HiringManagerJdService:
    return HiringManagerJdService(conn=None, jd_extractor=StubJdExtractor(data))


@pytest.mark.asyncio
async def test_auto_fill_maps_extracted_data_to_response():
    dto = AutoFillJdRequest(
        description='Công ty Fintech tìm Backend Developer 2-4 năm kinh nghiệm.'
    )
    actor_id = uuid4()
    service = _service(_extracted())

    result = await service.auto_fill(actor_id, dto)

    assert result.role == 'Backend Developer'
    assert result.level == 'Middle'
    assert result.workplace.employment_type == 'FULL_TIME'
    assert result.workplace.work_location == 'TP.HCM'
    assert result.experience_range.min_experience_months == 24
    assert result.experience_range.max_experience_months == 48
    # Canonical chuẩn hóa qua bảng synonym dùng chung với CV
    must = result.skills_config.must_have_skills
    assert [(s.name, s.canonical, s.min_proficiency) for s in must] == [
        ('Python', 'python', 'strong'),
        ('PostgreSQL', 'postgresql', 'working'),
        ('Go', 'golang', 'working'),
        ('Django REST Framework', 'django_rest_framework', 'working'),
    ]
    assert [s.canonical for s in result.skills_config.nice_to_have_skills] == [
        'docker'
    ]
    assert result.domains == ['Fintech']
    assert result.technical_focus == [
        'api_design', 'message_queue', 'cloud_infrastructure'
    ]
    # Backend dùng description gốc, không dùng LLM description
    assert result.description == dto.description
    assert result.education.required_degree == 'bachelor'
    assert result.languages[0].requirement_type == 'preferred_reading'
    assert result.languages[0].min_level == 'intermediate'
    assert result.status == 'DRAFT'
    assert result.parse_status == 'PENDING'
    assert result.created_by == actor_id


@pytest.mark.asyncio
async def test_auto_fill_level_null_maps_to_empty_string():
    data = _extracted()
    data.level = None
    dto = AutoFillJdRequest(description='Cần tuyển dev Python 3 năm kinh nghiệm.')
    service = _service(data)

    result = await service.auto_fill(uuid4(), dto)

    assert result.level == ''


@pytest.mark.asyncio
async def test_auto_fill_invalid_llm_output_maps_to_502():
    dto = AutoFillJdRequest(description='Cần tuyển dev Python 3 năm kinh nghiệm.')
    service = _service(ExtractionOutputError('bad payload'))

    with pytest.raises(JdDomainError) as exc_info:
        await service.auto_fill(uuid4(), dto)

    assert exc_info.value.status == 502
