"""Tests for skill OR-group resolution and scoring integration."""

from uuid import uuid4

from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.scorers.tech_skills_scorer import TechSkillsScorer
from modules.scoring.application.skill_requirements import resolve_skill_requirements
from modules.scoring.domain.models import ScoringInput
from tests.cv.scoring_test import _make_service


def test_infer_backend_or_group_from_legacy_flat_must_have():
    must = [
        {'canonical': 'git', 'min_proficiency': None},
        {'canonical': 'csharp', 'min_proficiency': None},
        {'canonical': 'dotnet', 'min_proficiency': None},
        {'canonical': 'java', 'min_proficiency': None},
        {'canonical': 'spring', 'min_proficiency': None},
        {'canonical': 'python', 'min_proficiency': None},
        {'canonical': 'fastapi', 'min_proficiency': None},
    ]
    resolved = resolve_skill_requirements(must, None)
    assert len(resolved.or_groups) == 1
    assert len(resolved.core_must_have) == 1
    assert resolved.core_must_have[0]['canonical'] == 'git'


def test_csharp_stack_does_not_penalize_missing_java():
    jd = build_jd_context(
        jd_id=uuid4(),
        level='JUNIOR',
        must_have_skills=[
            {'canonical': 'git', 'min_proficiency': None},
            {'canonical': 'csharp', 'min_proficiency': None},
            {'canonical': 'dotnet', 'min_proficiency': None},
            {'canonical': 'java', 'min_proficiency': None},
            {'canonical': 'spring', 'min_proficiency': None},
            {'canonical': 'python', 'min_proficiency': None},
            {'canonical': 'fastapi', 'min_proficiency': None},
        ],
        nice_to_have_skills=[],
        min_experience_months=None,
        max_experience_months=None,
        domains=[],
        technical_focus=[],
        required_degree='none',
        preferred_majors=[],
        education_is_strict=False,
        languages=[],
        cert_required=[],
        cert_preferred=[],
    )
    cv = build_cv_context(
        cv_id=uuid4(),
        proven_skills=[
            {'canonical': 'csharp', 'total_months_used': 18},
            {'canonical': 'git', 'total_months_used': 12},
        ],
        declared_skills=[{'canonical': 'dotnet'}],
        work_experiences=[],
        projects=[],
        total_months_of_experience=18,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    penalty = PenaltyCalculator().calculate(cv, jd)
    assert penalty.missing_must_have_penalty == 0.0
    assert 'java' not in penalty.missing_must_have_skills


def test_infer_frontend_styling_or_group():
    must = [
        {'canonical': 'react', 'min_proficiency': None},
        {'canonical': 'tailwind', 'min_proficiency': None},
        {'canonical': 'ant_design', 'min_proficiency': None},
        {'canonical': 'material_ui', 'min_proficiency': None},
    ]
    resolved = resolve_skill_requirements(must, None)
    assert len(resolved.or_groups) == 1
    assert resolved.or_groups[0]['group_name'] == 'Styling Libraries'
    assert resolved.core_must_have[0]['canonical'] == 'react'


def test_keyword_stuffing_skipped_when_depth_incomplete():
    calc = PenaltyCalculator()
    jd = build_jd_context(
        jd_id=uuid4(),
        level='JUNIOR',
        must_have_skills=[],
        nice_to_have_skills=[],
        min_experience_months=None,
        max_experience_months=None,
        domains=[],
        technical_focus=[],
        required_degree='none',
        preferred_majors=[],
        education_is_strict=False,
        languages=[],
        cert_required=[],
        cert_preferred=[],
    )
    cv = build_cv_context(
        cv_id=uuid4(),
        proven_skills=[],
        declared_skills=[{'canonical': 'x'}],
        work_experiences=[{'position': 'Dev', 'company_name': 'Co'}],
        projects=[],
        total_months_of_experience=0,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
        keyword_stuffing_ratio=0.9,
    )
    assert cv.depth_evaluation_complete is False
    assert calc.calculate(cv, jd).keyword_stuffing_penalty == 0.0


def test_dynamic_weights_redistribute_edu_lang():
    service = _make_service()
    jd = build_jd_context(
        jd_id=uuid4(),
        level='JUNIOR',
        must_have_skills=[{'canonical': 'python', 'min_proficiency': None}],
        nice_to_have_skills=[],
        min_experience_months=None,
        max_experience_months=None,
        domains=[],
        technical_focus=[],
        required_degree='none',
        preferred_majors=[],
        education_is_strict=False,
        languages=[],
        cert_required=[],
        cert_preferred=[],
    )
    cv = build_cv_context(
        cv_id=uuid4(),
        proven_skills=[{'canonical': 'python', 'total_months_used': 24}],
        declared_skills=[],
        work_experiences=[],
        projects=[],
        total_months_of_experience=24,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    result = service.score(ScoringInput(jd=jd, cv=cv))
    assert result.weights_used.education == 0.0
    assert result.weights_used.language_cert == 0.0
    assert result.weights_used.tech_skills > 0.35