"""Chuẩn hóa yêu cầu kỹ năng JD: AND (core must-have) + OR (skill_or_groups).

Dùng chung cho TechSkillsScorer và PenaltyCalculator.
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.skill_canonical import resolve_skill_canonical

# Nhánh stack — nếu JD flat chứa ≥2 nhánh trong cùng nhóm → gộp thành or_group (legacy).
_BACKEND_STACK_BRANCHES: list[frozenset[str]] = [
    frozenset({'csharp', 'dotnet', 'aspnet', 'asp_net'}),
    frozenset({'java', 'spring', 'spring_boot'}),
    frozenset({'nodejs', 'nestjs', 'express'}),
    frozenset({'python', 'fastapi', 'django', 'flask'}),
    frozenset({'golang', 'gin', 'echo'}),
]

_STYLING_BRANCHES: list[frozenset[str]] = [
    frozenset({'tailwind', 'tailwindcss'}),
    frozenset({'antd', 'ant_design'}),
    frozenset({'mui', 'material_ui'}),
    frozenset({'styled_components'}),
    frozenset({'bootstrap'}),
    frozenset({'chakra', 'chakra_ui'}),
    frozenset({'shadcn_ui'}),
]

_STATE_BRANCHES: list[frozenset[str]] = [
    frozenset({'redux', 'redux_toolkit'}),
    frozenset({'zustand'}),
    frozenset({'recoil'}),
    frozenset({'mobx'}),
    frozenset({'jotai'}),
    frozenset({'pinia'}),
]

_OR_GROUP_SPECS: list[tuple[str, list[frozenset[str]]]] = [
    ('Backend Stack', _BACKEND_STACK_BRANCHES),
    ('Styling Libraries', _STYLING_BRANCHES),
    ('State Management', _STATE_BRANCHES),
]

_FRONTEND_ROLE_HINTS = ('frontend', 'front-end', 'front end')
_FRONTEND_CORE_SKILLS = frozenset({
    'javascript', 'typescript', 'react', 'vuejs', 'vue', 'nuxt', 'angular',
    'html5', 'html', 'css3', 'css', 'git',
})
_SECONDARY_MISSING_WEIGHT = 0.5


@dataclass(frozen=True)
class ResolvedSkillRequirements:
    core_must_have: list[dict]
    or_groups: list[dict]
    total_units: int


def _skill_canonical(skill: dict) -> str:
    return resolve_skill_canonical(skill.get('canonical') or '')


def _canonicals_in_must_have(must_have: list[dict]) -> set[str]:
    return {c for s in must_have if (c := _skill_canonical(s))}


def infer_or_groups_from_flat_must_have(
    must_have: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Tách nhóm OR khi JD cũ gộp nhiều stack/thư viện thay thế vào must_have."""
    present = _canonicals_in_must_have(must_have)
    inferred: list[dict] = []
    in_or: set[str] = set()

    for group_name, branches in _OR_GROUP_SPECS:
        matched_branches: list[list[str]] = []
        for branch in branches:
            hit = sorted(present & branch)
            if hit:
                matched_branches.append(hit)
        if len(matched_branches) < 2:
            continue
        inferred.append({
            'group_name': group_name,
            'min_match': 1,
            'options': matched_branches,
        })
        in_or.update(c for branch in matched_branches for c in branch)

    if not inferred:
        return must_have, []

    core = [s for s in must_have if _skill_canonical(s) not in in_or]
    return core, inferred


def _normalize_or_groups(raw: list[dict] | None) -> list[dict]:
    groups: list[dict] = []
    for g in raw or []:
        options = g.get('options') or []
        norm_options: list[list[str]] = []
        for opt in options:
            if isinstance(opt, list):
                canon = [
                    resolve_skill_canonical(str(x))
                    for x in opt
                    if str(x).strip()
                ]
                canon = [c for c in canon if c]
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


def jd_target_canonicals(
    must_have_skills: list[dict],
    skill_or_groups: list[dict] | None = None,
    nice_to_have_skills: list[dict] | None = None,
) -> set[str]:
    """Mọi canonical JD dùng cho stuffing / stack-relevance."""
    resolved = resolve_skill_requirements(must_have_skills, skill_or_groups)
    out: set[str] = set()
    for skill in resolved.core_must_have:
        canonical = _skill_canonical(skill)
        if canonical:
            out.add(canonical)
    for group in resolved.or_groups:
        for branch in group.get('options') or []:
            out.update(str(x).strip() for x in branch if str(x).strip())
    for skill in nice_to_have_skills or []:
        canonical = _skill_canonical(skill)
        if canonical:
            out.add(canonical)
    return out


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


def _is_frontend_role(role: str) -> bool:
    role_l = (role or '').lower()
    return any(hint in role_l for hint in _FRONTEND_ROLE_HINTS)


def missing_unit_weight(canonical: str, role: str = '') -> float:
    """Thiếu thư viện phụ (Next.js, WebSocket…) trọng số thấp hơn core stack."""
    if _is_frontend_role(role) and canonical not in _FRONTEND_CORE_SKILLS:
        return _SECONDARY_MISSING_WEIGHT
    return 1.0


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


def weighted_missing_units(
    resolved: ResolvedSkillRequirements,
    cv_proven: dict[str, int],
    cv_declared: set[str],
    role: str = '',
) -> float:
    weight = 0.0
    for skill in resolved.core_must_have:
        c = _skill_canonical(skill)
        if c and not cv_has_canonical(cv_proven, cv_declared, c):
            weight += missing_unit_weight(c, role)
    for group in resolved.or_groups:
        if not or_group_satisfied(group, cv_proven, cv_declared):
            weight += 1.0
    return weight
