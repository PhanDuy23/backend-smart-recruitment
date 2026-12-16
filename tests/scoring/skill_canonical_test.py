"""Chuẩn hóa canonical JD ↔ CV (restfulapi/html5/git cơ bản)."""

from uuid import uuid4

from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.skill_requirements import resolve_skill_requirements
from shared.skill_canonical import resolve_skill_canonical


def test_restfulapi_collapses_to_rest_api():
    assert resolve_skill_canonical('restfulapi') == 'rest_api'
    assert resolve_skill_canonical('RESTful API') == 'rest_api'
    assert resolve_skill_canonical('rest_api') == 'rest_api'


def test_html5_css3_collapse_to_html_css():
    assert resolve_skill_canonical('html5') == 'html'
    assert resolve_skill_canonical('CSS3') == 'css'
    assert resolve_skill_canonical('CSS Modules') == 'css'


def test_git_basic_and_javascript_es6():
    assert resolve_skill_canonical('Git cơ bản') == 'git'
    assert resolve_skill_canonical('JavaScript (ES6+)') == 'javascript'


def test_jd_restfulapi_matches_cv_rest_api_proven():
    jd = build_jd_context(
        jd_id=uuid4(),
        level='JUNIOR',
        role='Frontend Developer',
        must_have_skills=[{'canonical': 'restfulapi', 'min_proficiency': None}],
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
        proven_skills=[{'canonical': 'rest_api', 'total_months_used': 12}],
        declared_skills=[],
        work_experiences=[],
        projects=[],
        total_months_of_experience=12,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    penalty = PenaltyCalculator().calculate(cv, jd)
    assert penalty.missing_must_have_penalty == 0.0
    assert penalty.missing_must_have_skills == []


def test_work_skills_canonical_count_as_proven():
    jd = build_jd_context(
        jd_id=uuid4(),
        level='JUNIOR',
        must_have_skills=[{'canonical': 'tailwind', 'min_proficiency': None}],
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
        declared_skills=[{'canonical': 'tailwind'}],
        work_experiences=[{
            'position': 'Frontend',
            'company_name': 'Co',
            'skills_canonical': ['tailwind', 'ant_design'],
            'duration_months': 12,
        }],
        projects=[],
        total_months_of_experience=12,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    assert 'tailwind' in cv.proven_skills
    assert 'tailwind' not in cv.declared_only_skills
    assert PenaltyCalculator().calculate(cv, jd).missing_must_have_penalty == 0.0


def test_pinia_satisfies_state_management_or_group():
    resolved = resolve_skill_requirements(
        [{'canonical': 'react'}],
        [{'group_name': 'State Management', 'min_match': 1, 'options': [['redux'], ['pinia']]}],
    )
    from modules.scoring.application.skill_requirements import or_group_satisfied

    assert or_group_satisfied(
        resolved.or_groups[0], {'pinia': 6}, set(),
    )
