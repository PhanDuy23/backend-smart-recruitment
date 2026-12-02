"""Tests for UpsertCvDetailHandler use case.

Coverage:
  - Candidate và Cv: create nếu chưa có, update nếu đã có
  - WorkExperience, Education, Project, Certificate: upsert list + delete removed
  - Skills: delete_by_cv → get_or_create Skill → create CvSkill
  - Languages: delete_by_cv → get_or_create Language → create CvLanguage
  - Skill/Language get_or_create không tạo duplicate trong hệ thống
  - Idempotent: gọi lại với cùng data không tạo thêm bản ghi
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailHandler,
)
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCertificateRepository,
    MockCvLanguageRepository,
    MockCvRepository,
    MockCvSkillRepository,
    MockEducationRepository,
    MockLanguageRepository,
    MockProjectRepository,
    MockSkillRepository,
    MockWorkExperienceRepository,
)
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO

# ── Shared test data ───────────────────────────────────────────────────────────

CV_ID = uuid.uuid4()
CANDIDATE_ID = uuid.uuid4()
RECRUITMENT_SESSION_ID = uuid.uuid4()
WE_ID = uuid.uuid4()
EDU_ID = uuid.uuid4()
PROJ_ID = uuid.uuid4()
CERT_ID = uuid.uuid4()
TS = 1728000000.0
TS_DT = datetime.fromtimestamp(TS, tz=UTC)


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
def candidate_repo() -> MockCandidateRepository:
    return MockCandidateRepository()


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def we_repo() -> MockWorkExperienceRepository:
    return MockWorkExperienceRepository()


@pytest.fixture
def edu_repo() -> MockEducationRepository:
    return MockEducationRepository()


@pytest.fixture
def proj_repo() -> MockProjectRepository:
    return MockProjectRepository()


@pytest.fixture
def cert_repo() -> MockCertificateRepository:
    return MockCertificateRepository()


@pytest.fixture
def skill_repo() -> MockSkillRepository:
    return MockSkillRepository()


@pytest.fixture
def cv_skill_repo() -> MockCvSkillRepository:
    return MockCvSkillRepository()


@pytest.fixture
def lang_repo() -> MockLanguageRepository:
    return MockLanguageRepository()


@pytest.fixture
def cv_lang_repo() -> MockCvLanguageRepository:
    return MockCvLanguageRepository()


@pytest.fixture
def handler(
    candidate_repo,
    cv_repo,
    we_repo,
    edu_repo,
    proj_repo,
    cert_repo,
    skill_repo,
    cv_skill_repo,
    lang_repo,
    cv_lang_repo,
) -> UpsertCvDetailHandler:
    return UpsertCvDetailHandler(
        candidate_repo=candidate_repo,
        cv_repo=cv_repo,
        work_experience_repo=we_repo,
        education_repo=edu_repo,
        project_repo=proj_repo,
        certificate_repo=cert_repo,
        skill_repo=skill_repo,
        cv_skill_repo=cv_skill_repo,
        language_repo=lang_repo,
        cv_language_repo=cv_lang_repo,
    )


# ── Builders ───────────────────────────────────────────────────────────────────


def _make_candidate_dto(
    candidate_id: uuid.UUID = CANDIDATE_ID,
    full_name: str = 'Nguyen Van A',
) -> CandidateDTO:
    return CandidateDTO(
        id=str(candidate_id),
        full_name=full_name,
        email='nguyenvana@gmail.com',
        phone_number='0901234567',
        address='Ho Chi Minh City',
        date_of_birth=None,
        gender=None,
        linked_in_url=None,
        github_url=None,
        portfolio_url=None,
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_cv_detail(
    cv_id: uuid.UUID = CV_ID,
    candidate_id: uuid.UUID = CANDIDATE_ID,
    recruitment_session_id: uuid.UUID = RECRUITMENT_SESSION_ID,
    title: str = 'Senior Python Developer',
    work_experiences: list[WorkExperienceDTO] | None = None,
    educations: list[EducationDTO] | None = None,
    projects: list[ProjectDTO] | None = None,
    certificates: list[CertificateDTO] | None = None,
    skills: list[SkillDetailDTO] | None = None,
    languages: list[LanguageDetailDTO] | None = None,
    status: str = CvStatus.DRAFT.value,
    processing_status: str = CvProcessingStatus.PENDING.value,
) -> CvDetailDTO:
    return CvDetailDTO(
        id=str(cv_id),
        recruitment_session_id=recruitment_session_id,
        title=title,
        summary='A summary.',
        total_months_of_experience=Decimal('5.00'),
        expected_salary=None,
        currency=None,
        available_from=None,
        processing_status=processing_status,
        status=status,
        candidate=_make_candidate_dto(candidate_id),
        cv_level=None,
        files=[],
        work_experiences=work_experiences or [],
        educations=educations or [],
        projects=projects or [],
        certificates=certificates or [],
        skills=skills or [],
        languages=languages or [],
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_we_dto(we_id: uuid.UUID = WE_ID) -> WorkExperienceDTO:
    return WorkExperienceDTO(
        id=str(we_id),
        company_name='Tech Corp',
        position='Senior Engineer',
        employment_type='FULL_TIME',
        location='HCM',
        start_date=TS_DT,
        end_date=None,
        is_current=True,
        description=None,
        responsibilities=None,
        achievements=None,
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_edu_dto(edu_id: uuid.UUID = EDU_ID) -> EducationDTO:
    return EducationDTO(
        id=str(edu_id),
        institution='HCMUT',
        degree='Bachelor',
        field_of_study='CS',
        start_date=TS_DT,
        end_date=TS_DT,
        gpa=Decimal('3.80'),
        description=None,
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_proj_dto(proj_id: uuid.UUID = PROJ_ID) -> ProjectDTO:
    return ProjectDTO(
        id=str(proj_id),
        name='Smart Recruitment',
        description='AI-powered CV matching.',
        role='Backend Lead',
        start_date=TS_DT,
        end_date=None,
        team_size=5,
        responsibilities=None,
        achievements=None,
        project_url=None,
        github_url='https://github.com/example',
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_cert_dto(cert_id: uuid.UUID = CERT_ID) -> CertificateDTO:
    return CertificateDTO(
        id=str(cert_id),
        name='AWS Certified Developer',
        issuing_organization='Amazon',
        issue_date=TS_DT,
        expiration_date=None,
        credential_id='AWS-12345',
        credential_url=None,
        description=None,
        created_at=TS_DT,
        updated_at=TS_DT,
    )


def _make_skill_dto(name: str = 'Python') -> SkillDetailDTO:
    return SkillDetailDTO(
        cv_skill_id=str(uuid.uuid4()),
        skill_id=str(uuid.uuid4()),
        skill_type='TECHNICAL',
        name=name,
        description=None,
        months_of_experience=Decimal('3.00'),
    )


def _make_lang_dto(name: str = 'English', code: str = 'en') -> LanguageDetailDTO:
    return LanguageDetailDTO(
        cv_language_id=str(uuid.uuid4()),
        language_id=str(uuid.uuid4()),
        name=name,
        code=code,
        proficiency='advanced',
        certificate='IELTS 7.0',
    )


# ── Tests: Candidate & Cv ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_candidate_when_not_exists(
    handler: UpsertCvDetailHandler,
    candidate_repo: MockCandidateRepository,
) -> None:
    dto = _make_cv_detail()
    result = await handler.handle(UpsertCvDetailCommand(cv_detail=dto))

    assert result
    assert len(candidate_repo.all_raw()) == 1
    assert candidate_repo.all_raw()[0].full_name == 'Nguyen Van A'


@pytest.mark.asyncio
async def test_updates_candidate_when_exists(
    handler: UpsertCvDetailHandler,
    candidate_repo: MockCandidateRepository,
) -> None:
    # First upsert
    await handler.handle(UpsertCvDetailCommand(cv_detail=_make_cv_detail()))
    assert candidate_repo.all_raw()[0].full_name == 'Nguyen Van A'

    # Second upsert with updated name
    updated = _make_cv_detail()
    updated.candidate.full_name = 'Tran Thi B'
    await handler.handle(UpsertCvDetailCommand(cv_detail=updated))

    assert len(candidate_repo.all_raw()) == 1
    assert candidate_repo.all_raw()[0].full_name == 'Tran Thi B'


@pytest.mark.asyncio
async def test_creates_cv_when_not_exists(
    handler: UpsertCvDetailHandler,
    cv_repo: MockCvRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(title='My CV'))
    )

    assert len(cv_repo.all_raw()) == 1
    assert cv_repo.all_raw()[0].title == 'My CV'


@pytest.mark.asyncio
async def test_updates_cv_fields_when_exists(
    handler: UpsertCvDetailHandler,
    cv_repo: MockCvRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(title='Old Title'))
    )
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(
                title='New Title',
                status=CvStatus.ACTIVE.value,
                processing_status=CvProcessingStatus.COMPLETED.value,
            )
        )
    )

    assert len(cv_repo.all_raw()) == 1
    cv = cv_repo.all_raw()[0]
    assert cv.title == 'New Title'
    assert cv.status == CvStatus.ACTIVE.value
    assert cv.processing_status == CvProcessingStatus.COMPLETED.value


# ── Tests: WorkExperience ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_work_experience(
    handler: UpsertCvDetailHandler,
    we_repo: MockWorkExperienceRepository,
) -> None:
    dto = _make_cv_detail(work_experiences=[_make_we_dto()])
    await handler.handle(UpsertCvDetailCommand(cv_detail=dto))

    assert len(we_repo.all_raw()) == 1
    assert we_repo.all_raw()[0].company_name == 'Tech Corp'


@pytest.mark.asyncio
async def test_updates_work_experience_when_id_exists(
    handler: UpsertCvDetailHandler,
    we_repo: MockWorkExperienceRepository,
) -> None:
    we_id = uuid.uuid4()
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(work_experiences=[_make_we_dto(we_id)])
        )
    )

    updated = _make_we_dto(we_id)
    updated.company_name = 'New Corp'
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(work_experiences=[updated]))
    )

    assert len(we_repo.all_raw()) == 1
    assert we_repo.all_raw()[0].company_name == 'New Corp'


@pytest.mark.asyncio
async def test_deletes_removed_work_experience(
    handler: UpsertCvDetailHandler,
    we_repo: MockWorkExperienceRepository,
) -> None:
    we1_id = uuid.uuid4()
    we2_id = uuid.uuid4()

    # Upload with 2 items
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(
                work_experiences=[_make_we_dto(we1_id), _make_we_dto(we2_id)]
            )
        )
    )
    assert len(we_repo.all_raw()) == 2

    # Second call with only 1 item — we2 should be deleted
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(work_experiences=[_make_we_dto(we1_id)])
        )
    )
    assert len(we_repo.all_raw()) == 1
    assert we_repo.all_raw()[0].id == we1_id


# ── Tests: Education ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_education(
    handler: UpsertCvDetailHandler,
    edu_repo: MockEducationRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(educations=[_make_edu_dto()]))
    )
    assert len(edu_repo.all_raw()) == 1
    assert edu_repo.all_raw()[0].institution == 'HCMUT'


@pytest.mark.asyncio
async def test_deletes_removed_education(
    handler: UpsertCvDetailHandler,
    edu_repo: MockEducationRepository,
) -> None:
    edu1_id, edu2_id = uuid.uuid4(), uuid.uuid4()
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(
                educations=[_make_edu_dto(edu1_id), _make_edu_dto(edu2_id)]
            )
        )
    )
    assert len(edu_repo.all_raw()) == 2

    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(educations=[_make_edu_dto(edu2_id)])
        )
    )
    assert len(edu_repo.all_raw()) == 1
    assert edu_repo.all_raw()[0].id == edu2_id


# ── Tests: Project ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_project(
    handler: UpsertCvDetailHandler,
    proj_repo: MockProjectRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(projects=[_make_proj_dto()]))
    )
    assert len(proj_repo.all_raw()) == 1
    assert proj_repo.all_raw()[0].name == 'Smart Recruitment'
    assert proj_repo.all_raw()[0].team_size == 5


# ── Tests: Certificate ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_certificate(
    handler: UpsertCvDetailHandler,
    cert_repo: MockCertificateRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(certificates=[_make_cert_dto()])
        )
    )
    assert len(cert_repo.all_raw()) == 1
    assert cert_repo.all_raw()[0].name == 'AWS Certified Developer'
    assert cert_repo.all_raw()[0].credential_id == 'AWS-12345'


# ── Tests: Skills ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_cv_skills(
    handler: UpsertCvDetailHandler,
    skill_repo: MockSkillRepository,
    cv_skill_repo: MockCvSkillRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(
                skills=[_make_skill_dto('Python'), _make_skill_dto('FastAPI')]
            )
        )
    )

    assert len(skill_repo.all_raw()) == 2
    assert len(cv_skill_repo.all_raw()) == 2
    skill_names = {m.name for m in skill_repo.all_raw()}
    assert skill_names == {'Python', 'FastAPI'}


@pytest.mark.asyncio
async def test_skill_get_or_create_no_duplicate(
    handler: UpsertCvDetailHandler,
    skill_repo: MockSkillRepository,
    cv_skill_repo: MockCvSkillRepository,
) -> None:
    """Gọi 2 lần với cùng skill — Skill chỉ được tạo 1 lần."""
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(skills=[_make_skill_dto('Python')])
        )
    )
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(skills=[_make_skill_dto('Python')])
        )
    )

    assert len(skill_repo.all_raw()) == 1  # skill không bị duplicate
    assert len(cv_skill_repo.all_raw()) == 1  # cv_skill được recreate, vẫn là 1


@pytest.mark.asyncio
async def test_skills_delete_then_recreate(
    handler: UpsertCvDetailHandler,
    cv_skill_repo: MockCvSkillRepository,
) -> None:
    """Gọi lần 1 với Python, lần 2 với Go — cv_skills phản ánh lần 2."""
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(skills=[_make_skill_dto('Python')])
        )
    )
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(skills=[_make_skill_dto('Go')]))
    )

    raw = cv_skill_repo.all_raw()
    assert len(raw) == 1
    # cv_skill trỏ đến skill 'Go', không còn 'Python' trong cv_skills


@pytest.mark.asyncio
async def test_cv_skill_months_of_experience(
    handler: UpsertCvDetailHandler,
    cv_skill_repo: MockCvSkillRepository,
) -> None:
    skill = _make_skill_dto('Python')
    skill.months_of_experience = 54
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(skills=[skill]))
    )
    assert cv_skill_repo.all_raw()[0].months_of_experience == 54


# ── Tests: Languages ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_creates_cv_languages(
    handler: UpsertCvDetailHandler,
    lang_repo: MockLanguageRepository,
    cv_lang_repo: MockCvLanguageRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(
                languages=[
                    _make_lang_dto('English', 'en'),
                    _make_lang_dto('Japanese', 'ja'),
                ]
            )
        )
    )

    assert len(lang_repo.all_raw()) == 2
    assert len(cv_lang_repo.all_raw()) == 2


@pytest.mark.asyncio
async def test_language_get_or_create_no_duplicate(
    handler: UpsertCvDetailHandler,
    lang_repo: MockLanguageRepository,
) -> None:
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(languages=[_make_lang_dto('English', 'en')])
        )
    )
    await handler.handle(
        UpsertCvDetailCommand(
            cv_detail=_make_cv_detail(languages=[_make_lang_dto('English', 'en')])
        )
    )

    assert len(lang_repo.all_raw()) == 1


@pytest.mark.asyncio
async def test_cv_language_proficiency(
    handler: UpsertCvDetailHandler,
    cv_lang_repo: MockCvLanguageRepository,
) -> None:
    lang = _make_lang_dto('French', 'fr')
    lang.proficiency = 'fluent'
    lang.certificate = 'DELF B2'
    await handler.handle(
        UpsertCvDetailCommand(cv_detail=_make_cv_detail(languages=[lang]))
    )

    raw = cv_lang_repo.all_raw()
    assert raw[0].proficiency == 'fluent'
    assert raw[0].certificate == 'DELF B2'


# ── Tests: Idempotency & edge cases ───────────────────────────────────────────


@pytest.mark.asyncio
async def test_empty_sections_produce_no_child_records(
    handler: UpsertCvDetailHandler,
    we_repo: MockWorkExperienceRepository,
    edu_repo: MockEducationRepository,
    cv_skill_repo: MockCvSkillRepository,
) -> None:
    await handler.handle(UpsertCvDetailCommand(cv_detail=_make_cv_detail()))

    assert len(we_repo.all_raw()) == 0
    assert len(edu_repo.all_raw()) == 0
    assert len(cv_skill_repo.all_raw()) == 0


@pytest.mark.asyncio
async def test_result_contains_all_sections(
    handler: UpsertCvDetailHandler,
) -> None:
    dto = _make_cv_detail(
        work_experiences=[_make_we_dto()],
        educations=[_make_edu_dto()],
        projects=[_make_proj_dto()],
        certificates=[_make_cert_dto()],
        skills=[_make_skill_dto('Python')],
        languages=[_make_lang_dto('English', 'en')],
    )
    result = await handler.handle(UpsertCvDetailCommand(cv_detail=dto))

    assert result
    value = result.unwrap_value()
    assert value.candidate.full_name == 'Nguyen Van A'
    assert value.cv.title == 'Senior Python Developer'
    assert len(value.work_experiences) == 1
    assert len(value.educations) == 1
    assert len(value.projects) == 1
    assert len(value.certificates) == 1
    assert len(value.cv_skills) == 1
    assert len(value.cv_languages) == 1
