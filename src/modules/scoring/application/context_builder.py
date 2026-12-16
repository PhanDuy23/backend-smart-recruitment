"""ContextBuilder — build ScoringInput từ JD entity và CVProfile đã enriched.

Không có logic chấm điểm ở đây. Chỉ map/transform data sang contract nội bộ
của scoring pipeline (JdScoringContext, CvScoringContext).

Thứ tự resolve trọng số:
  1. JD.scoring_weights nếu tổng xấp xỉ 1.0 (tolerance 0.01)
  2. SCORING_WEIGHTS_PRESETS[JD.level.upper()] nếu level hợp lệ
  3. DEFAULT_SCORING_WEIGHTS (= preset MIDDLE)
"""

from __future__ import annotations

from uuid import UUID

from modules.scoring.domain.constants import (
    DEFAULT_SCORING_WEIGHTS,
    SCORING_WEIGHTS_PRESETS,
)
from shared.skill_canonical import resolve_skill_canonical
from modules.scoring.domain.models import (
    CvScoringContext,
    JdScoringContext,
    ScoringInput,
    ScoringWeights,
)

_WEIGHTS_SUM_TOLERANCE = 0.01


def _remap_skill(skill: dict) -> dict:
    mapped = dict(skill)
    mapped['canonical'] = resolve_skill_canonical(skill.get('canonical') or '')
    return mapped


def _remap_or_groups(groups: list[dict] | None) -> list[dict]:
    remapped: list[dict] = []
    for group in groups or []:
        options = []
        for branch in group.get('options') or []:
            if not isinstance(branch, list):
                continue
            tokens = [resolve_skill_canonical(str(x)) for x in branch if str(x).strip()]
            tokens = [t for t in tokens if t]
            if tokens:
                options.append(tokens)
        if options:
            remapped.append({**group, 'options': options})
    return remapped


def _resolve_weights(
    jd_weights: dict[str, float] | None,
    level: str | None,
) -> ScoringWeights:
    """Resolve trọng số theo thứ tự ưu tiên: JD → preset level → default."""
    if jd_weights:
        total = sum(jd_weights.values())
        if abs(total - 1.0) <= _WEIGHTS_SUM_TOLERANCE:
            return ScoringWeights(
                tech_skills=jd_weights.get('tech_skills', 0.35),
                experience_depth=jd_weights.get('experience_depth', 0.30),
                domain_semantic=jd_weights.get('domain_semantic', 0.20),
                education=jd_weights.get('education', 0.10),
                language_cert=jd_weights.get('language_cert', 0.05),
            )

    if level:
        preset = SCORING_WEIGHTS_PRESETS.get(level.upper())
        if preset:
            return ScoringWeights(**preset)

    return ScoringWeights(**DEFAULT_SCORING_WEIGHTS)


def build_jd_context(
    *,
    jd_id: UUID,
    level: str | None,
    must_have_skills: list[dict],
    nice_to_have_skills: list[dict],
    min_experience_months: int | None,
    max_experience_months: int | None,
    domains: list[str],
    technical_focus: list[str],
    required_degree: str,
    preferred_majors: list[str],
    education_is_strict: bool,
    languages: list[dict],
    cert_required: list[str],
    cert_preferred: list[str],
    skill_or_groups: list[dict] | None = None,
    role: str = '',
    scoring_weights: dict[str, float] | None = None,
    description: str = '',
) -> JdScoringContext:
    """Build JdScoringContext từ fields của JD entity."""
    weights = _resolve_weights(scoring_weights, level)
    return JdScoringContext(
        jd_id=jd_id,
        level=level.upper() if level else None,
        must_have_skills=[_remap_skill(s) for s in must_have_skills],
        nice_to_have_skills=[_remap_skill(s) for s in nice_to_have_skills],
        skill_or_groups=_remap_or_groups(skill_or_groups),
        role=role or '',
        min_experience_months=min_experience_months,
        max_experience_months=max_experience_months,
        domains=domains,
        technical_focus=technical_focus,
        required_degree=required_degree or 'none',
        preferred_majors=[m.lower() for m in preferred_majors],
        education_is_strict=education_is_strict,
        languages=languages,
        cert_required=cert_required,
        cert_preferred=cert_preferred,
        weights=weights,
        description=description,
    )


def build_cv_context(
    *,
    cv_id: UUID,
    proven_skills: list[dict],
    declared_skills: list[dict],
    work_experiences: list[dict],
    projects: list[dict],
    total_months_of_experience: int,
    educations: list[dict],
    languages: list[dict],
    certificates: list[dict],
    all_domains: list[str],
    all_technical_focus: list[str],
    job_hopping_detected: bool = False,
    employment_gaps_months: int = 0,
    keyword_stuffing_ratio: float = 0.0,
    depth_evaluation_complete: bool | None = None,
    experience_summary_text: str = '',
) -> CvScoringContext:
    """Build CvScoringContext từ CVProfile đã enriched.

    proven_skills  : list[{canonical, total_months_used}] từ CVProfile.proven_skills
    declared_skills: list[{canonical}] từ CVProfile.skills (tất cả listed skills)
    """
    proven_map: dict[str, int] = {}
    for item in proven_skills:
        canonical = resolve_skill_canonical(item.get('canonical') or '')
        if not canonical:
            continue
        months = int(item.get('total_months_used', 0) or 0)
        proven_map[canonical] = max(proven_map.get(canonical, 0), months)
    for item in work_experiences:
        canonicals = item.get('skills_canonical') or []
        months = int(item.get('duration_months') or 0)
        for raw in canonicals:
            canonical = resolve_skill_canonical(str(raw))
            if canonical:
                proven_map[canonical] = max(proven_map.get(canonical, 0), months)
    for item in projects:
        canonicals = item.get('skills_canonical') or []
        months = int(item.get('duration_months') or 0)
        for raw in canonicals:
            canonical = resolve_skill_canonical(str(raw))
            if canonical:
                proven_map[canonical] = max(proven_map.get(canonical, 0), months)
    proven_set = set(proven_map.keys())

    declared_only: set[str] = set()
    for item in declared_skills:
        canonical = resolve_skill_canonical(item.get('canonical') or '')
        if canonical and canonical not in proven_set:
            declared_only.add(canonical)

    if depth_evaluation_complete is None:
        exp_items = work_experiences + projects
        if not exp_items:
            depth_complete = True
        else:
            depth_complete = all(
                item.get('depth_evaluation') for item in exp_items
            )
    else:
        depth_complete = depth_evaluation_complete

    return CvScoringContext(
        cv_id=cv_id,
        proven_skills=proven_map,
        declared_only_skills=declared_only,
        work_experiences=work_experiences,
        projects=projects,
        total_months_of_experience=total_months_of_experience or 0,
        educations=educations,
        languages=languages,
        certificates=certificates,
        all_domains=all_domains,
        all_technical_focus=all_technical_focus,
        job_hopping_detected=job_hopping_detected,
        employment_gaps_months=employment_gaps_months,
        keyword_stuffing_ratio=keyword_stuffing_ratio,
        depth_evaluation_complete=depth_complete,
        experience_summary_text=experience_summary_text,
    )


def build_scoring_input(
    jd_context: JdScoringContext,
    cv_context: CvScoringContext,
) -> ScoringInput:
    return ScoringInput(jd=jd_context, cv=cv_context)
