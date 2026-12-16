"""Chuẩn hóa yêu cầu kỹ năng JD: AND (core must-have) + OR (skill_or_groups).

Dùng chung cho TechSkillsScorer và PenaltyCalculator.
"""

from __future__ import annotations

from dataclasses import dataclass

# Nhánh stack backend — nếu JD flat chứa ≥2 nhánh → gộp thành 1 or_group (legacy).
_BACKEND_STACK_BRANCHES: list[frozenset[str]] = [
    frozenset({'csharp', 'dotnet', 'aspnet', 'asp_net'}),
    frozenset({'java', 'spring', 'spring_boot'}),
    frozenset({'nodejs', 'nestjs', 'express'}),
    frozenset({'python', 'fastapi', 'django', 'flask'}),
    frozenset({'golang', 'gin', 'echo'}),
]


@dataclass(frozen=True)
class ResolvedSkillRequirements:
    core_must_have: list[dict]
    or_groups: list[dict]
    total_units: int


def _skill_canonical(skill: dict) -> str:
    return (skill.get('canonical') or '').strip()


def _canonicals_in_must_have(must_have: list[dict]) -> set[str]:
    return {c for s in must_have if (c := _skill_canonical(s))}


def infer_or_groups_from_flat_must_have(
    must_have: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Tách nhóm OR khi JD cũ gộp nhiều stack vào must_have (AND ảo)."""
    present = _canonicals_in_must_have(must_have)
    matched_branches: list[list[str]] = []

    for branch in _BACKEND_STACK_BRANCHES:
        hit = sorted(present & branch)
        if hit:
            matched_branches.append(hit)

    if len(matched_branches) < 2:
        return must_have, []

    or_group = {
        'group_name': 'Backend Stack',
        'min_match': 1,
        'options': matched_branches,
    }
    in_or = {c for branch in matched_branches for c in branch}
    core = [s for s in must_have if _skill_canonical(s) not in in_or]
    return core, [or_group]


def _normalize_or_groups(raw: list[dict] | None) -> list[dict]:
    groups: list[dict] = []
    for g in raw or []:
        options = g.get('options') or []
        norm_options: list[list[str]] = []
        for opt in options:
            if isinstance(opt, list):
                canon = [str(x).strip() for x in opt if str(x).strip()]
            else:
                canon = []
            if canon:
                norm_options.append(canon)
        if not norm_options:
            continue
        groups.append({
            'group_name': g.get('group_name') or 'Skill alternative',
            'min_match': max(1, int(g.get('min_match') or 1)),
            'options': norm_options,
        })
    return groups


def resolve_skill_requirements(
    must_have_skills: list[dict],
    skill_or_groups: list[dict] | None = None,
) -> ResolvedSkillRequirements:
    explicit = _normalize_or_groups(skill_or_groups)
    if explicit:
        in_or = {c for g in explicit for branch in g['options'] for c in branch}
        core = [s for s in must_have_skills if _skill_canonical(s) not in in_or]
        or_groups = explicit
    else:
        core, or_groups = infer_or_groups_from_flat_must_have(must_have_skills)

    total = len(core) + len(or_groups)
    return ResolvedSkillRequirements(
        core_must_have=core,
        or_groups=or_groups,
        total_units=max(total, 1),
    )


def cv_has_canonical(cv_proven: dict[str, int], cv_declared: set[str], canonical: str) -> bool:
    return canonical in cv_proven or canonical in cv_declared


def or_group_satisfied(
    group: dict,
    cv_proven: dict[str, int],
    cv_declared: set[str],
) -> bool:
    min_match = max(1, int(group.get('min_match') or 1))
    branches_met = 0
    for branch in group.get('options') or []:
        if any(cv_has_canonical(cv_proven, cv_declared, c) for c in branch):
            branches_met += 1
    return branches_met >= min_match


def missing_requirement_labels(
    resolved: ResolvedSkillRequirements,
    cv_proven: dict[str, int],
    cv_declared: set[str],
) -> list[str]:
    """Nhãn thiếu cho penalty — không liệt kê từng stack OR không chọn."""
    missing: list[str] = []
    for skill in resolved.core_must_have:
        c = _skill_canonical(skill)
        if c and not cv_has_canonical(cv_proven, cv_declared, c):
            missing.append(c)
    for group in resolved.or_groups:
        if not or_group_satisfied(group, cv_proven, cv_declared):
            name = group.get('group_name') or 'skill_or_group'
            missing.append(f'or:{name}')
    return missing


def count_missing_units(
    resolved: ResolvedSkillRequirements,
    cv_proven: dict[str, int],
    cv_declared: set[str],
) -> int:
    missing = 0
    for skill in resolved.core_must_have:
        c = _skill_canonical(skill)
        if c and not cv_has_canonical(cv_proven, cv_declared, c):
            missing += 1
    for group in resolved.or_groups:
        if not or_group_satisfied(group, cv_proven, cv_declared):
            missing += 1
    return missing