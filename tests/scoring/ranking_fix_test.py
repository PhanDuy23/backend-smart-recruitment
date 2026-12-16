"""Hồi quy các lỗi xếp hạng còn lại (failed CV, stuffing, hopping, stack relevance)."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

from modules.cv.application.services.cv_enrichment import CvEnrichmentService
from modules.cv.domain.enums import CvProcessingStatus
from modules.cv.domain.value_objects import ExperienceStats
from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.cv_scoring_orchestrator import is_cv_ready_for_scoring
from modules.scoring.application.scorers.exp_depth_scorer import ExpDepthScorer
from modules.scoring.application.scorers.lang_cert_scorer import LangCertScorer
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.skill_requirements import resolve_skill_requirements
from modules.scoring.domain.models import ScoringInput
from tests.cv.scoring_test import _make_service


JD_ID = uuid4()
CV_ID = uuid4()

_FE_MUST = [
    {'canonical': 'html5', 'min_proficiency': None},
    {'canonical': 'css3', 'min_proficiency': None},
    {'canonical': 'javascript', 'min_proficiency': None},
    {'canonical': 'typescript', 'min_proficiency': None},
    {'canonical': 'react', 'min_proficiency': None},
    {'canonical': 'nextjs', 'min_proficiency': None},
    {'canonical': 'git', 'min_proficiency': None},
    {'canonical': 'restfulapi', 'min_proficiency': None},
    {'canonical': 'websocket', 'min_proficiency': None},
]


def _jd(**kwargs):
    defaults = dict(
        jd_id=JD_ID,
        level='JUNIOR',
        role='Frontend Developer',
        must_have_skills=_FE_MUST,
        nice_to_have_skills=[],
        min_experience_months=None,
        max_experience_months=None,
        domains=[],
        technical_focus=[],
        required_degree='college',
        preferred_majors=[],
        education_is_strict=False,
        languages=[],
        cert_required=[],
        cert_preferred=[],
    )
    return build_jd_context(**{**defaults, **kwargs})


def _cv(**kwargs):
    defaults = dict(
        cv_id=CV_ID,
        proven_skills=[],
        declared_skills=[],
        work_experiences=[],
        projects=[],
        total_months_of_experience=12,
        educations=[{
            'degree': 'bachelor', 'is_tech_major': True,
            'gpa': None, 'gpa_scale': None, 'field_of_study': '',
        }],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    return build_cv_context(**{**defaults, **kwargs})


def _depth(complexity=3, impact=3, ownership='Contributor'):
    return {
        'technical_complexity_score': complexity,
        'impact_score': impact,
        'ownership_level': ownership,
    }


def test_failed_cv_is_not_ready_for_scoring():
    assert is_cv_ready_for_scoring(CvProcessingStatus.COMPLETED) is True
    assert is_cv_ready_for_scoring(CvProcessingStatus.PROCESSING) is True
    assert is_cv_ready_for_scoring(CvProcessingStatus.FAILED) is False
    assert is_cv_ready_for_scoring(CvProcessingStatus.PENDING) is False
    assert is_cv_ready_for_scoring('failed') is False
    assert is_cv_ready_for_scoring('review_required') is False


def test_same_jd_same_must_have_units_for_all_cvs():
    jd_skills = _FE_MUST
    resolved_a = resolve_skill_requirements(jd_skills, None)
    resolved_b = resolve_skill_requirements(list(jd_skills), None)
    assert resolved_a.total_units == resolved_b.total_units


def test_missing_secondary_frontend_skills_penalty_under_10():
    calc = PenaltyCalculator()
    jd = _jd()
    cv = _cv(
        proven_skills=[
            {'canonical': 'html5', 'total_months_used': 12},
            {'canonical': 'css3', 'total_months_used': 12},
            {'canonical': 'javascript', 'total_months_used': 12},
            {'canonical': 'typescript', 'total_months_used': 12},
            {'canonical': 'react', 'total_months_used': 12},
            {'canonical': 'git', 'total_months_used': 12},
        ],
    )
    detail = calc.calculate(cv, jd)
    assert set(detail.missing_must_have_skills) <= {'nextjs', 'rest_api', 'websocket'}
    assert detail.missing_must_have_penalty < 10.0
    assert detail.missing_must_have_penalty != 30.0


def test_uiux_without_jd_skills_has_no_stuffing_penalty():
    calc = PenaltyCalculator()
    jd = _jd()
    cv = _cv(
        declared_skills=[
            {'canonical': 'figma'},
            {'canonical': 'photoshop'},
            {'canonical': 'illustrator'},
        ],
        work_experiences=[{
            'position': 'UI/UX Designer',
            'company_name': 'Studio',
            'skills_canonical': ['figma'],
            'depth_evaluation': _depth(4, 4, 'Feature Owner'),
        }],
        keyword_stuffing_ratio=0.9,
    )
    assert calc.calculate(cv, jd).keyword_stuffing_penalty == 0.0


def test_intern_plus_short_fresher_is_not_job_hopping():
    calc = PenaltyCalculator()
    jd = _jd()
    cv = _cv(
        job_hopping_detected=True,
        total_months_of_experience=7,
        work_experiences=[
            {
                'position': 'Intern Frontend',
                'employment_type': 'INTERNSHIP',
                'duration_months': 3,
                'depth_evaluation': _depth(),
            },
            {
                'position': 'Fresher Frontend',
                'employment_type': 'FULL_TIME',
                'duration_months': 4,
                'depth_evaluation': _depth(),
            },
        ],
    )
    assert calc.calculate(cv, jd).job_hopping_penalty == 0.0


def test_enrichment_skips_internship_when_flagging_job_hopping():
    svc = CvEnrichmentService(
        synonym_dict={},
        tech_majors=frozenset(),
        recognized_certs=frozenset(),
        skill_categories={},
    )
    ref = datetime.now(UTC)
    intern = SimpleNamespace(
        start_date=ref - timedelta(days=210),
        end_date=ref - timedelta(days=120),
        duration_months=3,
        employment_type='INTERNSHIP',
        position='Intern Frontend',
        is_current=False,
    )
    fresher = SimpleNamespace(
        start_date=ref - timedelta(days=110),
        end_date=None,
        duration_months=4,
        employment_type='FULL_TIME',
        position='Fresher Frontend',
        is_current=True,
    )
    stats = ExperienceStats(
        total_formal_exp_months=4,
        total_internship_months=3,
        avg_tenure_months=3.5,
        domains=(),
        technical_focus=(),
    )
    flags = svc._detect_red_flags([intern, fresher], [], [], ref, stats)
    assert flags.job_hopping_detected is False


def test_java_backend_exp_lower_than_react_on_frontend_jd():
    scorer = ExpDepthScorer()
    jd = _jd()
    rubric = _depth(4, 4, 'Feature Owner')
    java = _cv(work_experiences=[{
        'position': 'Junior Backend Developer',
        'company_name': 'Bank',
        'skills_canonical': ['java', 'spring'],
        'depth_evaluation': rubric,
    }])
    react = _cv(work_experiences=[{
        'position': 'Junior Frontend Developer',
        'company_name': 'Agency',
        'skills_canonical': ['react', 'typescript'],
        'depth_evaluation': rubric,
    }])
    java_score, java_detail = scorer.score(java, jd)
    react_score, react_detail = scorer.score(react, jd)
    assert java_detail[0].normalized_score < react_detail[0].normalized_score
    assert java_score < react_score


def test_college_not_strict_redistributes_education_weight():
    service = _make_service()
    result = service.score(ScoringInput(jd=_jd(), cv=_cv(
        proven_skills=[{'canonical': 'react', 'total_months_used': 12}],
    )))
    assert result.weights_used.education == 0.0
    assert result.weights_used.tech_skills > 0.35


def test_preferred_language_scores_from_cv_not_default_100():
    scorer = LangCertScorer()
    jd = _jd(languages=[{
        'language': 'English',
        'requirement_type': 'preferred_communication',
        'min_level': 'intermediate',
    }])
    missing = _cv()
    met = _cv(languages=[{
        'language_name': 'English', 'proficiency': 'advanced', 'certificate': None,
    }])
    missing_score, missing_detail = scorer.score(missing, jd)
    met_score, met_detail = scorer.score(met, jd)
    assert missing_detail['lang_details'][0]['met'] is False
    assert met_detail['lang_details'][0]['met'] is True
    assert missing_score < met_score


def _fe_cv(*, proven, title, skills, complexity=3):
    return _cv(
        proven_skills=[{'canonical': s, 'total_months_used': 12} for s in proven],
        work_experiences=[{
            'position': title,
            'company_name': 'Co',
            'skills_canonical': skills,
            'depth_evaluation': _depth(complexity, complexity, 'Contributor'),
        }],
    )


def test_frontend_synthetic_ranking_order():
    service = _make_service()
    jd = _jd()
    khoa = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=['html5', 'css3', 'javascript', 'typescript', 'react', 'nextjs', 'git', 'restfulapi', 'websocket'],
        title='Junior Frontend Developer',
        skills=['html5', 'css3', 'javascript', 'typescript', 'react', 'nextjs', 'git'],
        complexity=4,
    )))
    vy = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=['html5', 'css3', 'javascript', 'typescript', 'react', 'git'],
        title='Junior Frontend Developer',
        skills=['html5', 'css3', 'javascript', 'typescript', 'react'],
        complexity=3,
    )))
    duc_anh = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=['javascript', 'typescript', 'react', 'git'],
        title='Junior Frontend Developer',
        skills=['javascript', 'typescript', 'react'],
        complexity=3,
    )))
    huy = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=['html5', 'css3', 'javascript', 'git'],
        title='Junior Frontend Developer',
        skills=['vuejs', 'nuxt'],
        complexity=3,
    )))
    bao = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=['javascript', 'git'],
        title='Junior Backend Developer',
        skills=['java', 'spring'],
        complexity=4,
    )))
    tam = service.score(ScoringInput(jd=jd, cv=_fe_cv(
        proven=[],
        title='UI/UX Designer',
        skills=['figma', 'photoshop'],
        complexity=4,
    )))
    ordered = [khoa, vy, duc_anh, huy, bao, tam]
    scores = [r.final_score for r in ordered]
    assert scores == sorted(scores, reverse=True)
    assert khoa.final_score > vy.final_score > duc_anh.final_score
    assert duc_anh.final_score > bao.final_score
    assert bao.final_score >= tam.final_score
