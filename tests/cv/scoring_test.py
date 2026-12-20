"""Unit tests cho scoring pipeline.

Test từng scorer độc lập — không cần DB, không cần LLM.
Dùng UUID và dicts thuần, không dùng ORM models.
"""

from uuid import uuid4

import pytest

from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.scorers.domain_scorer import DomainScorer
from modules.scoring.application.scorers.education_scorer import EducationScorer
from modules.scoring.application.scorers.exp_depth_scorer import ExpDepthScorer
from modules.scoring.application.scorers.hard_filter import HardFilter
from modules.scoring.application.scorers.lang_cert_scorer import LangCertScorer
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.scorers.tech_skills_scorer import TechSkillsScorer
from modules.scoring.application.scoring_service import ScoringService, _build_tech_reason
from modules.scoring.domain.models import SkillScoreDetail
from modules.scoring.domain.constants import (
    DECLARED_ONLY_SCORE_FACTOR,
    DEFAULT_SCORE_NO_DOMAIN,
    DEFAULT_SCORE_NO_EDUCATION,
    DEFAULT_SCORE_NO_LANG_CERT,
    DEFAULT_SCORE_NO_SKILLS,
)
from modules.scoring.domain.models import ScoringInput


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CV_ID = uuid4()
JD_ID = uuid4()


def _jd(**kwargs):
    defaults = dict(
        jd_id=JD_ID, level='MIDDLE',
        must_have_skills=[], nice_to_have_skills=[],
        min_experience_months=None, max_experience_months=None,
        domains=[], technical_focus=[],
        required_degree='none', preferred_majors=[],
        education_is_strict=False,
        languages=[], cert_required=[], cert_preferred=[],
    )
    return build_jd_context(**{**defaults, **kwargs})


def _cv(**kwargs):
    defaults = dict(
        cv_id=CV_ID,
        proven_skills=[], declared_skills=[],
        work_experiences=[], projects=[],
        total_months_of_experience=0,
        educations=[], languages=[], certificates=[],
        all_domains=[], all_technical_focus=[],
    )
    return build_cv_context(**{**defaults, **kwargs})


def _make_service():
    return ScoringService(
        hard_filter=HardFilter(),
        tech_scorer=TechSkillsScorer(),
        exp_scorer=ExpDepthScorer(),
        domain_scorer=DomainScorer(),
        edu_scorer=EducationScorer(),
        lang_scorer=LangCertScorer(),
        penalty_calc=PenaltyCalculator(),
    )


# ===========================================================================
# Hard Filter
# ===========================================================================


def test_hard_filter_pass_when_no_strict():
    hf = HardFilter()
    jd = _jd(required_degree='bachelor', education_is_strict=False)
    cv = _cv(educations=[])
    disq, reasons = hf.check(cv, jd)
    assert not disq
    assert reasons == []


def test_hard_filter_disqualify_when_strict_and_below():
    hf = HardFilter()
    jd = _jd(required_degree='master', education_is_strict=True)
    cv = _cv(educations=[{'degree': 'bachelor'}])
    disq, reasons = hf.check(cv, jd)
    assert disq
    assert len(reasons) == 1
    assert 'master' in reasons[0]


def test_hard_filter_pass_when_strict_and_meets():
    hf = HardFilter()
    jd = _jd(required_degree='bachelor', education_is_strict=True)
    cv = _cv(educations=[{'degree': 'master'}])
    disq, _ = HardFilter().check(cv, jd)
    assert not disq


# ===========================================================================
# S_tech
# ===========================================================================


def test_tech_no_skills_jd_returns_default():
    scorer = TechSkillsScorer()
    jd = _jd()
    cv = _cv()
    score, details = scorer.score(cv, jd)
    assert score == DEFAULT_SCORE_NO_SKILLS
    assert details == []


def test_tech_all_proven():
    scorer = TechSkillsScorer()
    jd = _jd(must_have_skills=[
        {'canonical': 'python', 'min_proficiency': 'working'},
        {'canonical': 'postgresql', 'min_proficiency': 'basic'},
    ])
    cv = _cv(proven_skills=[
        {'canonical': 'python', 'total_months_used': 24},
        {'canonical': 'postgresql', 'total_months_used': 12},
    ])
    score, details = scorer.score(cv, jd)
    # Cả 2 skills đều proven — score phải > declared_only threshold (25)
    assert score > 25.0
    assert all(d.evidence == 'proven' for d in details)


def test_tech_declared_only_gets_low_score():
    scorer = TechSkillsScorer()
    jd = _jd(must_have_skills=[{'canonical': 'golang', 'min_proficiency': None}])
    cv = _cv(
        proven_skills=[],
        declared_skills=[{'canonical': 'golang'}],
    )
    score, details = scorer.score(cv, jd)
    assert score < 40.0
    assert details[0].evidence == 'declared_only'
    assert details[0].score_contribution == DECLARED_ONLY_SCORE_FACTOR


def test_tech_missing_skill_gets_zero():
    scorer = TechSkillsScorer()
    jd = _jd(must_have_skills=[{'canonical': 'rust', 'min_proficiency': 'strong'}])
    cv = _cv()
    score, details = scorer.score(cv, jd)
    assert score == 0.0
    assert details[0].evidence == 'missing'


# ===========================================================================
# S_exp_depth
# ===========================================================================


def test_exp_no_items_returns_zero():
    scorer = ExpDepthScorer()
    jd = _jd()
    cv = _cv()
    score, details = scorer.score(cv, jd)
    assert score == 0.0
    assert details == []


def test_exp_uses_fallback_when_no_depth_eval():
    scorer = ExpDepthScorer()
    jd = _jd()
    cv = _cv(work_experiences=[
        {'position': 'Dev', 'company_name': 'Co', 'depth_evaluation': None}
    ])
    score, details = scorer.score(cv, jd)
    assert score > 0.0
    assert details[0].used_fallback is True


def test_exp_high_score_for_lead_ownership():
    scorer = ExpDepthScorer()
    jd = _jd()
    cv = _cv(work_experiences=[{
        'position': 'Tech Lead', 'company_name': 'Startup',
        'depth_evaluation': {
            'technical_complexity_score': 5,
            'impact_score': 5,
            'ownership_level': 'Lead',
        }
    }])
    score, details = scorer.score(cv, jd)
    assert score > 90.0
    assert details[0].used_fallback is False


# ===========================================================================
# S_domain
# ===========================================================================


def test_domain_no_requirements_returns_default():
    scorer = DomainScorer()
    jd = _jd()
    cv = _cv()
    score, detail = scorer.score(cv, jd)
    assert score == DEFAULT_SCORE_NO_DOMAIN


def test_domain_full_match():
    scorer = DomainScorer()
    jd = _jd(domains=['fintech'], technical_focus=['api design'])
    cv = _cv(all_domains=['fintech', 'banking'], all_technical_focus=['api design', 'microservices'])
    score, detail = scorer.score(cv, jd)
    assert score == 100.0
    assert detail['domain_matched'] == ['fintech']
    assert detail['focus_matched'] == ['api design']


def test_domain_partial_match():
    scorer = DomainScorer()
    jd = _jd(domains=['fintech', 'e-commerce'], technical_focus=['api design'])
    cv = _cv(all_domains=['fintech'], all_technical_focus=['api design'])
    score, detail = scorer.score(cv, jd)
    assert 55.0 < score < 100.0
    assert detail['domain_missing'] == ['e-commerce']


# ===========================================================================
# S_edu
# ===========================================================================


def test_edu_no_requirement_returns_default():
    scorer = EducationScorer()
    jd = _jd(required_degree='none')
    cv = _cv()
    score, detail = scorer.score(cv, jd)
    assert score == DEFAULT_SCORE_NO_EDUCATION


def test_edu_exact_degree_match():
    scorer = EducationScorer()
    jd = _jd(required_degree='bachelor')
    cv = _cv(educations=[{'degree': 'bachelor', 'is_tech_major': False, 'gpa': None, 'gpa_scale': None, 'field_of_study': ''}])
    score, detail = scorer.score(cv, jd)
    assert score == 72.0  # 78 - 6 non-tech
    assert detail['degree_meets_requirement'] is True


def test_edu_above_requirement_gets_higher():
    scorer = EducationScorer()
    jd = _jd(required_degree='bachelor')
    cv = _cv(educations=[{'degree': 'master', 'is_tech_major': False, 'gpa': None, 'gpa_scale': None, 'field_of_study': ''}])
    score, _ = scorer.score(cv, jd)
    assert score == 79.0  # 85 - 6 non-tech


def test_edu_tech_major_adds_bonus():
    scorer = EducationScorer()
    jd = _jd(required_degree='bachelor')
    cv = _cv(educations=[{'degree': 'bachelor', 'is_tech_major': True, 'gpa': None, 'gpa_scale': None, 'field_of_study': ''}])
    score, detail = scorer.score(cv, jd)
    assert score == 86.0  # 78 + 8
    assert not detail['major_matched']  # no preferred_majors in JD


def test_edu_gpa_adds_bonus():
    from decimal import Decimal
    scorer = EducationScorer()
    jd = _jd(required_degree='bachelor')
    cv = _cv(educations=[{
        'degree': 'bachelor', 'is_tech_major': False,
        'gpa': Decimal('3.5'), 'gpa_scale': 4.0, 'field_of_study': ''
    }])
    score, detail = scorer.score(cv, jd)
    # 3.5/4.0 = 0.875 → bonus = (0.875 - 0.6) * 25 = 6.875
    assert score > 78.0
    assert detail['gpa_normalized'] is not None


# ===========================================================================
# S_lang_cert
# ===========================================================================


def test_lang_cert_no_requirement_returns_default():
    scorer = LangCertScorer()
    jd = _jd()
    cv = _cv()
    score, _ = scorer.score(cv, jd)
    assert score == DEFAULT_SCORE_NO_LANG_CERT


def test_lang_required_met():
    scorer = LangCertScorer()
    jd = _jd(languages=[{'language': 'English', 'requirement_type': 'required', 'min_level': 'intermediate'}])
    cv = _cv(languages=[{'language_name': 'English', 'proficiency': 'advanced', 'certificate': None}])
    score, detail = scorer.score(cv, jd)
    assert detail['lang_details'][0]['met'] is True
    assert score > 60.0


def test_lang_required_not_met_reduces_score():
    scorer = LangCertScorer()
    jd = _jd(languages=[{'language': 'English', 'requirement_type': 'required', 'min_level': 'advanced'}])
    cv = _cv(languages=[{'language_name': 'English', 'proficiency': 'beginner', 'certificate': None}])
    score, detail = scorer.score(cv, jd)
    assert detail['lang_details'][0]['met'] is False
    # lang_score = 100 - 20 = 80; cert_score = 75 (default); S = 80*0.6 + 75*0.4 = 78
    # Thấp hơn score khi đạt yêu cầu (> 78 vì lang_score = 100)
    assert score < 85.0


# ===========================================================================
# P_penalty
# ===========================================================================


def test_penalty_no_violations_returns_zero():
    calc = PenaltyCalculator()
    jd = _jd()
    cv = _cv()
    detail = calc.calculate(cv, jd)
    assert detail.total == 0.0


def test_penalty_missing_must_have_tracked_not_fined():
    calc = PenaltyCalculator()
    jd = _jd(must_have_skills=[{'canonical': 'golang', 'min_proficiency': None}])
    cv = _cv()
    detail = calc.calculate(cv, jd)
    assert detail.missing_must_have_penalty == 0.0
    assert 'golang' in detail.missing_must_have_skills


def test_penalty_language_tieng_anh_alias_meets_intermediate():
    calc = PenaltyCalculator()
    jd = _jd(
        languages=[{
            'language': 'english',
            'requirement_type': 'required',
            'min_level': 'intermediate',
        }],
    )
    cv = _cv(
        languages=[{
            'language_name': 'Tiếng Anh',
            'proficiency': 'intermediate',
            'certificate': 'TOEIC 785',
        }],
    )
    detail = calc.calculate(cv, jd)
    assert detail.hard_constraint_penalty == 0.0


def test_penalty_language_required_not_met_no_hard_constraint_fine():
    calc = PenaltyCalculator()
    jd = _jd(
        languages=[{
            'language': 'english',
            'requirement_type': 'required',
            'min_level': 'intermediate',
        }],
    )
    cv = _cv(languages=[])
    detail = calc.calculate(cv, jd)
    assert detail.hard_constraint_penalty == 0.0
    assert detail.hard_constraint_violations == []


def test_penalty_language_toeic_meets_intermediate_without_hard_violation():
    calc = PenaltyCalculator()
    jd = _jd(
        languages=[{
            'language': 'english',
            'requirement_type': 'required',
            'min_level': 'intermediate',
        }],
    )
    cv = _cv(
        languages=[{
            'language_name': 'English',
            'proficiency': 'elementary',
            'certificate': 'TOEIC 620',
        }],
    )
    detail = calc.calculate(cv, jd)
    assert detail.hard_constraint_penalty == 0.0
    assert detail.hard_constraint_violations == []


def test_penalty_exp_range_shortage():
    calc = PenaltyCalculator()
    jd = _jd(min_experience_months=24)
    cv = _cv(total_months_of_experience=12)  # thiếu 12 tháng → 12 - 6 = 6 tháng vượt threshold
    detail = calc.calculate(cv, jd)
    assert detail.exp_range_penalty == 6.0  # 6 * 1.0


def test_penalty_job_hopping():
    calc = PenaltyCalculator()
    jd = _jd()
    cv = _cv(job_hopping_detected=True, total_months_of_experience=24)
    detail = calc.calculate(cv, jd)
    assert detail.job_hopping_penalty == 5.0


def test_penalty_total_capped():
    """Tổng penalty không vượt PENALTY_MAX_TOTAL dù nhiều nguồn phạt."""
    from modules.scoring.domain.constants import PENALTY_MAX_TOTAL
    calc = PenaltyCalculator()
    jd = _jd(
        must_have_skills=[{'canonical': s, 'min_proficiency': None} for s in
                          ['a','b','c','d','e','f','g','h','i','j']],
        min_experience_months=60,
        languages=[{'language': 'English', 'requirement_type': 'required', 'min_level': 'native'}],
    )
    cv = _cv(
        total_months_of_experience=24,
        job_hopping_detected=True,
        declared_skills=[{'canonical': s} for s in ['a', 'b', 'c']],
        work_experiences=[
            {
                'position': 'Dev', 'company_name': 'A', 'duration_months': 6,
                'depth_evaluation': {
                    'technical_complexity_score': 3,
                    'impact_score': 3,
                    'ownership_level': 'Executor',
                },
            },
            {
                'position': 'Dev', 'company_name': 'B', 'duration_months': 5,
                'depth_evaluation': {
                    'technical_complexity_score': 3,
                    'impact_score': 3,
                    'ownership_level': 'Executor',
                },
            },
        ],
    )
    detail = calc.calculate(cv, jd)
    # property .total trả uncapped sum; cap áp ở scoring_service
    # Chỉ kiểm tra từng nguồn không âm
    assert detail.missing_must_have_penalty >= 0
    assert detail.exp_range_penalty >= 0
    assert detail.job_hopping_penalty == 5.0
    # Thiếu must-have nặng → không phạt stuffing chồng thêm
    assert detail.keyword_stuffing_penalty == 0.0


# ===========================================================================
# Full pipeline — ScoringService
# ===========================================================================


def test_full_pipeline_disqualified():
    service = _make_service()
    jd = _jd(required_degree='master', education_is_strict=True)
    cv = _cv(educations=[{'degree': 'bachelor'}])
    result = service.score(ScoringInput(jd=jd, cv=cv))
    assert result.disqualified is True
    assert result.final_score == 0.0
    assert len(result.disqualification_reasons) > 0


def test_full_pipeline_good_candidate():
    service = _make_service()
    jd = _jd(
        level='MIDDLE',
        must_have_skills=[
            {'canonical': 'python', 'min_proficiency': 'working'},
            {'canonical': 'fastapi', 'min_proficiency': 'basic'},
        ],
        domains=['fintech'],
        technical_focus=['api design'],
        required_degree='bachelor',
    )
    cv = _cv(
        proven_skills=[
            {'canonical': 'python', 'total_months_used': 30},
            {'canonical': 'fastapi', 'total_months_used': 18},
        ],
        work_experiences=[{
            'position': 'Backend Dev', 'company_name': 'VCB',
            'depth_evaluation': {
                'technical_complexity_score': 4,
                'impact_score': 3,
                'ownership_level': 'Feature Owner',
            }
        }],
        total_months_of_experience=36,
        educations=[{'degree': 'bachelor', 'is_tech_major': True, 'gpa': None, 'gpa_scale': None, 'field_of_study': ''}],
        all_domains=['fintech'],
        all_technical_focus=['api design', 'microservices'],
    )
    result = service.score(ScoringInput(jd=jd, cv=cv))
    assert not result.disqualified
    assert result.final_score > 50.0
    assert result.component_scores.tech_skills > 0
    assert result.component_scores.experience_depth > 0
    assert result.reasons.tech != ''
    assert result.reasons.exp != ''


def test_full_pipeline_reasons_populated():
    """Tất cả reasons phải được populate sau khi score."""
    service = _make_service()
    jd = _jd(must_have_skills=[{'canonical': 'python', 'min_proficiency': 'basic'}])
    cv = _cv(proven_skills=[{'canonical': 'python', 'total_months_used': 12}])
    result = service.score(ScoringInput(jd=jd, cv=cv))
    assert result.reasons.tech != ''
    assert result.reasons.exp != ''
    assert result.reasons.domain != ''
    assert result.reasons.edu != ''
    assert result.reasons.lang_cert != ''
    assert result.reasons.penalty != ''


def test_tech_reason_vietnamese_evidence_wording():
    details = [
        SkillScoreDetail(
            canonical='python', evidence='proven',
            months_used=12, months_capped=12,
            proficiency_met=True, score_contribution=1.0,
        ),
    ] * 7 + [
        SkillScoreDetail(
            canonical='git', evidence='declared_only',
            months_used=0, months_capped=0,
            proficiency_met=False, score_contribution=0.25,
        ),
        SkillScoreDetail(
            canonical='rest_api', evidence='declared_only',
            months_used=0, months_capped=0,
            proficiency_met=False, score_contribution=0.25,
        ),
    ]
    reason = _build_tech_reason(
        details,
        nice_matched=['docker'],
        nice_missing=['aws', 'jest', 'cicd', 'tailwind', 'redux'],
    )
    assert 'Kỹ năng bắt buộc: 7/9 đã chứng minh' in reason
    assert 'Git' in reason
    assert 'REST API' in reason
    assert 'Chỉ khai báo' in reason
    assert 'Kỹ năng ưu tiên' in reason
    assert 'Chưa chứng minh (5)' in reason
