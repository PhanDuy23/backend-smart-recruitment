from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from modules.ai.extract.domain.cv_profile import (
    Certificate,
    CVProfile,
    CVSkill,
    Education,
    Project,
    Skill,
    WorkExperience,
)
from modules.cv.application.extracted_profile_mapper import map_extracted_profile
from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailHandler,
    UpsertCvDetailResult,
)
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.certificate import (
    CertificateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.education import EducationModel
from modules.cv.infrastructure.persistence.models.tables.project import ProjectModel
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
)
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

RECRUITMENT_SESSION_ID = uuid4()


@pytest.mark.asyncio
async def test_partial_profile_can_be_saved() -> None:

    candidate = Candidate(full_name='Uploaded CV')
    cv = Cv(
        candidate_id=candidate.id,
        title='Uploaded CV',
        recruitment_session_id=RECRUITMENT_SESSION_ID,
    )
    profile = CVProfile(
        educations=[Education(description='Education section')],
        work_experiences=[WorkExperience(description='Experience section')],
        projects=[Project(description='Project section')],
        certificates=[Certificate(description='Certificate section')],
        skills=[
            CVSkill(skill=Skill(name='Communication', skill_type='soft_skill')),
            CVSkill(skill=Skill(name='JWT', skill_type='security')),
        ],
    )
    profile.candidate.email = 'candidate@example.com'
    profile.candidate.date_of_birth = date(2000, 1, 2)
    dto = map_extracted_profile(profile, candidate=candidate, cv=cv)
    candidate_repo = MockCandidateRepository()
    cv_repo = MockCvRepository()
    skill_repo = MockSkillRepository()
    await candidate_repo.create(candidate)
    await cv_repo.create(cv)
    handler = UpsertCvDetailHandler(
        candidate_repo,
        cv_repo,
        MockWorkExperienceRepository(),
        MockEducationRepository(),
        MockProjectRepository(),
        MockCertificateRepository(),
        skill_repo,
        MockCvSkillRepository(),
        MockLanguageRepository(),
        MockCvLanguageRepository(),
    )
    result = await handler.handle(UpsertCvDetailCommand(cv_detail=dto))
    assert result, str(result.unwrap_error()) if not result else ''
    saved = result.unwrap_value()
    assert saved.candidate.id == candidate.id
    assert saved.cv.id == cv.id
    assert saved.candidate.full_name == 'Uploaded CV'
    assert saved.candidate.email == 'candidate@example.com'
    assert saved.candidate.phone_number is None
    assert saved.candidate.date_of_birth == datetime(2000, 1, 2, tzinfo=UTC).timestamp()
    assert saved.educations[0].institution is None
    assert saved.work_experiences[0].company_name is None
    assert saved.work_experiences[0].position is None
    assert saved.projects[0].name is None
    assert saved.certificates[0].name is None
    assert saved.educations[0].description == 'Education section'
    skill = await skill_repo.get_by_id(saved.cv_skills[0].skill_id)
    assert skill
    assert skill.skill_type.value == 'soft'

    security_skill = await skill_repo.get_by_id(saved.cv_skills[1].skill_id)
    assert security_skill
    assert security_skill.skill_type.value == 'other'

    _assert_sql_sections(saved)


def _assert_sql_sections(saved: UpsertCvDetailResult) -> None:
    # Verify real SQL tables accept description-only sections.
    engine = create_engine('sqlite:///:memory:')
    try:
        # FK target must exist before create_all builds cvs (avoid clobbering real ORM table in metadata).
        with engine.begin() as conn:
            conn.execute(
                text(
                    'CREATE TABLE recruitment_sessions (id TEXT NOT NULL PRIMARY KEY)'
                )
            )
        # Only CV section tables — full metadata may include jobs (jsonb_typeof) from other test imports.
        BaseModel.metadata.create_all(
            engine,
            tables=[
                CandidateModel.__table__,
                CvModel.__table__,
                EducationModel.__table__,
                WorkExperienceModel.__table__,
                ProjectModel.__table__,
                CertificateModel.__table__,
            ],
        )
        with Session(engine) as session:
            session.add(CandidateModel.from_entity(saved.candidate))
            session.execute(
                text('INSERT INTO recruitment_sessions (id) VALUES (:id)'),
                {'id': str(saved.cv.recruitment_session_id)},
            )
            session.add(CvModel.from_entity(saved.cv))
            session.add(EducationModel.from_entity(saved.educations[0]))
            session.add(WorkExperienceModel.from_entity(saved.work_experiences[0]))
            session.add(ProjectModel.from_entity(saved.projects[0]))
            session.add(CertificateModel.from_entity(saved.certificates[0]))
            session.commit()
            row = session.scalars(select(EducationModel)).one()
            assert row.institution is None
            assert row.description == 'Education section'
            experience = session.scalars(select(WorkExperienceModel)).one()
            assert experience.company_name is None
            assert experience.position is None
            assert experience.description == 'Experience section'
            project = session.scalars(select(ProjectModel)).one()
            assert project.name is None
            assert project.description == 'Project section'
            certificate = session.scalars(select(CertificateModel)).one()
            assert certificate.name is None
            assert certificate.description == 'Certificate section'
    finally:
        engine.dispose()


def test_empty_profile_preserves_upload_identity_and_names() -> None:
    candidate = Candidate(full_name='Original filename')
    cv = Cv(
        candidate_id=candidate.id,
        title='CV title',
        recruitment_session_id=RECRUITMENT_SESSION_ID,
    )
    profile = CVProfile(id=uuid4(), candidate_id=uuid4())
    dto = map_extracted_profile(profile, candidate=candidate, cv=cv)
    assert dto.id == str(cv.id)
    assert dto.candidate.id == str(candidate.id)
    assert dto.candidate.full_name == candidate.full_name
    assert dto.title == cv.title
    assert dto.skills == []
    assert dto.languages == []
    assert dto.candidate.email is None
