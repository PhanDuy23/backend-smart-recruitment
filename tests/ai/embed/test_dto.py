"""Tests cho DTO layer của ai/embed module.

Coverage:
  - BaseCvEmbedDTO: cv_id và tenant_id bắt buộc
  - SummaryEmbedInputDTO: kế thừa base, summary bắt buộc
  - EmbedResultDTO: vector, model, dim
  - CvEmbedInputDTO: root aggregator, các list mặc định rỗng
  - Các section DTO: trường bắt buộc và optional
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from modules.ai.embed.dto.base import BaseCvEmbedDTO
from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO

CV_ID = uuid.uuid4()
TENANT_ID = uuid.uuid4()


# ── BaseCvEmbedDTO ─────────────────────────────────────────────────────────────

class TestBaseCvEmbedDTO:
    def test_valid(self) -> None:
        dto = BaseCvEmbedDTO(cv_id=CV_ID, tenant_id=TENANT_ID)
        assert dto.cv_id == CV_ID
        assert dto.tenant_id == TENANT_ID

    def test_missing_cv_id_raises(self) -> None:
        with pytest.raises(Exception):
            BaseCvEmbedDTO(tenant_id=TENANT_ID)  # type: ignore[call-arg]

    def test_missing_tenant_id_raises(self) -> None:
        with pytest.raises(Exception):
            BaseCvEmbedDTO(cv_id=CV_ID)  # type: ignore[call-arg]


# ── SummaryEmbedInputDTO ───────────────────────────────────────────────────────

class TestSummaryEmbedInputDTO:
    def test_valid(self) -> None:
        dto = SummaryEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID, summary='Dev 5 years')
        assert dto.cv_id == CV_ID
        assert dto.tenant_id == TENANT_ID
        assert dto.summary == 'Dev 5 years'

    def test_inherits_base(self) -> None:
        assert issubclass(SummaryEmbedInputDTO, BaseCvEmbedDTO)

    def test_missing_summary_raises(self) -> None:
        with pytest.raises(Exception):
            SummaryEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID)  # type: ignore[call-arg]


# ── EmbedResultDTO ─────────────────────────────────────────────────────────────

class TestEmbedResultDTO:
    def test_valid(self) -> None:
        vector = [0.1] * 1024
        dto = EmbedResultDTO(vector=vector, model='BAAI/bge-m3', dim=1024)
        assert len(dto.vector) == 1024
        assert dto.model == 'BAAI/bge-m3'
        assert dto.dim == 1024

    def test_missing_fields_raises(self) -> None:
        with pytest.raises(Exception):
            EmbedResultDTO(model='BAAI/bge-m3', dim=1024)  # type: ignore[call-arg]


# ── ProfileEmbedInputDTO ───────────────────────────────────────────────────────

class TestProfileEmbedInputDTO:
    def test_all_optional(self) -> None:
        dto = ProfileEmbedInputDTO()
        assert dto.summary is None
        assert dto.total_years_of_experience is None

    def test_with_values(self) -> None:
        dto = ProfileEmbedInputDTO(summary='Senior Dev', total_years_of_experience=Decimal('5.5'))
        assert dto.summary == 'Senior Dev'
        assert dto.total_years_of_experience == Decimal('5.5')


# ── SkillEmbedInputDTO ─────────────────────────────────────────────────────────

class TestSkillEmbedInputDTO:
    def test_name_required(self) -> None:
        with pytest.raises(Exception):
            SkillEmbedInputDTO()  # type: ignore[call-arg]

    def test_valid_minimal(self) -> None:
        dto = SkillEmbedInputDTO(name='Python')
        assert dto.name == 'Python'
        assert dto.years_of_experience is None
        assert dto.description is None

    def test_valid_full(self) -> None:
        dto = SkillEmbedInputDTO(name='Python', years_of_experience=Decimal('3'), description='Backend')
        assert dto.years_of_experience == Decimal('3')


# ── WorkExperienceEmbedInputDTO ────────────────────────────────────────────────

class TestWorkExperienceEmbedInputDTO:
    def test_required_fields(self) -> None:
        with pytest.raises(Exception):
            WorkExperienceEmbedInputDTO(position='Dev')  # type: ignore[call-arg]

    def test_valid_minimal(self) -> None:
        dto = WorkExperienceEmbedInputDTO(company_name='FPT', position='Backend Dev')
        assert dto.company_name == 'FPT'
        assert dto.position == 'Backend Dev'
        assert dto.description is None
        assert dto.responsibilities is None
        assert dto.achievements is None

    def test_valid_full(self) -> None:
        dto = WorkExperienceEmbedInputDTO(
            company_name='FPT',
            position='Backend Dev',
            description='Build REST APIs',
            responsibilities='Design DB schema',
            achievements='Reduced latency by 30%',
        )
        assert dto.achievements == 'Reduced latency by 30%'


# ── EducationEmbedInputDTO ─────────────────────────────────────────────────────

class TestEducationEmbedInputDTO:
    def test_institution_required(self) -> None:
        with pytest.raises(Exception):
            EducationEmbedInputDTO()  # type: ignore[call-arg]

    def test_valid_minimal(self) -> None:
        dto = EducationEmbedInputDTO(institution='HCMUT')
        assert dto.institution == 'HCMUT'
        assert dto.degree is None
        assert dto.field_of_study is None
        assert dto.description is None

    def test_valid_full(self) -> None:
        dto = EducationEmbedInputDTO(
            institution='HCMUT',
            degree='Bachelor',
            field_of_study='Computer Science',
            description='GPA 3.8',
        )
        assert dto.degree == 'Bachelor'


# ── ProjectEmbedInputDTO ───────────────────────────────────────────────────────

class TestProjectEmbedInputDTO:
    def test_name_required(self) -> None:
        with pytest.raises(Exception):
            ProjectEmbedInputDTO()  # type: ignore[call-arg]

    def test_valid_minimal(self) -> None:
        dto = ProjectEmbedInputDTO(name='Smart CV')
        assert dto.name == 'Smart CV'
        assert dto.role is None
        assert dto.description is None

    def test_valid_full(self) -> None:
        dto = ProjectEmbedInputDTO(
            name='Smart CV',
            role='Backend Lead',
            description='CV search engine',
            responsibilities='API design',
            achievements='Launched on time',
        )
        assert dto.achievements == 'Launched on time'


# ── CertificateEmbedInputDTO ───────────────────────────────────────────────────

class TestCertificateEmbedInputDTO:
    def test_name_required(self) -> None:
        with pytest.raises(Exception):
            CertificateEmbedInputDTO()  # type: ignore[call-arg]

    def test_valid_minimal(self) -> None:
        dto = CertificateEmbedInputDTO(name='AWS SAA')
        assert dto.name == 'AWS SAA'
        assert dto.issuing_organization is None
        assert dto.description is None

    def test_valid_full(self) -> None:
        dto = CertificateEmbedInputDTO(name='AWS SAA', issuing_organization='Amazon')
        assert dto.issuing_organization == 'Amazon'


# ── CvEmbedInputDTO ────────────────────────────────────────────────────────────

class TestCvEmbedInputDTO:
    def _make_profile(self) -> ProfileEmbedInputDTO:
        return ProfileEmbedInputDTO(summary='Senior Dev')

    def test_required_fields(self) -> None:
        dto = CvEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID, profile=self._make_profile())
        assert dto.cv_id == CV_ID
        assert dto.tenant_id == TENANT_ID

    def test_lists_default_empty(self) -> None:
        dto = CvEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID, profile=self._make_profile())
        assert dto.skills == []
        assert dto.work_experiences == []
        assert dto.educations == []
        assert dto.projects == []
        assert dto.certificates == []

    def test_summary_optional(self) -> None:
        dto = CvEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID, profile=self._make_profile())
        assert dto.summary is None

    def test_summary_set(self) -> None:
        dto = CvEmbedInputDTO(
            cv_id=CV_ID, tenant_id=TENANT_ID,
            profile=self._make_profile(),
            summary='Experienced backend engineer',
        )
        assert dto.summary == 'Experienced backend engineer'

    def test_missing_profile_raises(self) -> None:
        with pytest.raises(Exception):
            CvEmbedInputDTO(cv_id=CV_ID, tenant_id=TENANT_ID)  # type: ignore[call-arg]

    def test_with_sections(self) -> None:
        dto = CvEmbedInputDTO(
            cv_id=CV_ID,
            tenant_id=TENANT_ID,
            profile=self._make_profile(),
            skills=[SkillEmbedInputDTO(name='Python')],
            work_experiences=[WorkExperienceEmbedInputDTO(company_name='FPT', position='Dev')],
        )
        assert len(dto.skills) == 1
        assert len(dto.work_experiences) == 1
