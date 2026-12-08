"""Tests cho embed text formatters."""

from __future__ import annotations

from modules.ai.embed.dto.profile import ProfileEmbedInputDTO, ProvenSkillEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO
from modules.ai.embed.text.cv import format_profile, format_project, format_skills, format_work_experience


def test_format_profile_includes_labels() -> None:
    text = format_profile(
        ProfileEmbedInputDTO(
            title='Senior Backend',
            level='Senior',
            total_months_of_experience=96,
            summary='Distributed systems.',
            domains=['e-commerce'],
            proven_skills=[ProvenSkillEmbedInputDTO(canonical='python', total_months_used=60)],
        )
    )
    assert text is not None
    assert 'Vị trí: Senior Backend' in text
    assert 'KN: 96 tháng' in text
    assert 'python (60 tháng)' in text
    assert 'Tóm tắt: Distributed systems.' in text


def test_format_skills_uses_ky_nang_prefix_and_canonical() -> None:
    text = format_skills(
        [SkillEmbedInputDTO(name='k8s', canonical='kubernetes', months_of_experience=12)],
        {'kubernetes'},
    )
    assert text is not None
    assert text.startswith('Kỹ năng:')
    assert 'kubernetes (k8s)' in text
    assert 'proven' in text


def test_format_work_experience_not_only_title() -> None:
    text = format_work_experience(
        WorkExperienceEmbedInputDTO(
            company_name='Tech Corp',
            position='Backend',
            duration_months=36,
            skills_canonical=['python'],
            achievements='Cut latency 40%',
        )
    )
    assert text is not None
    assert 'Thành tựu: Cut latency 40%' in text
    assert 'Kỹ năng: python' in text


def test_format_project_full() -> None:
    text = format_project(
        ProjectEmbedInputDTO(name='OSS Queue', role='Maintainer', description='Task queue')
    )
    assert text is not None
    assert 'Dự án: OSS Queue' in text
    assert 'Mô tả: Task queue' in text