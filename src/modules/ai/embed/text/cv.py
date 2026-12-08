"""Format CV sections for embedding (Vietnamese labels, v2 fields)."""

from __future__ import annotations

from modules.ai.embed.dto.certificate import CertificateEmbedInputDTO
from modules.ai.embed.dto.education import EducationEmbedInputDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.work_experience import WorkExperienceEmbedInputDTO
from modules.ai.embed.text.common import (
    clean,
    finish,
    join_csv,
    join_header,
    labeled,
    skill_label,
)

_PROVEN_LIMIT = 12


def format_profile(profile: ProfileEmbedInputDTO) -> str | None:
    months = profile.total_months_of_experience
    kn = f'KN: {months} tháng' if months is not None else None
    header = join_header(
        [
            labeled('Vị trí', profile.title) or '',
            labeled('Cấp bậc', profile.level) or '',
            kn or '',
        ]
    )
    proven_bits: list[str] = []
    for item in (profile.proven_skills or [])[:_PROVEN_LIMIT]:
        canon = clean(item.canonical)
        if not canon:
            continue
        if item.total_months_used is not None:
            proven_bits.append(f'{canon} ({item.total_months_used} tháng)')
        else:
            proven_bits.append(canon)
    lang_bits: list[str] = []
    for lang in profile.languages or []:
        name = clean(lang.name)
        if not name:
            continue
        cert = clean(lang.certificate)
        lang_bits.append(f'{name} ({cert})' if cert else name)
    return finish(
        [
            header or None,
            labeled('Lĩnh vực', join_csv(profile.domains)),
            labeled('Trọng tâm', join_csv(profile.technical_focus)),
            labeled('Kỹ năng đã chứng minh', ', '.join(proven_bits) if proven_bits else None),
            labeled('Ngôn ngữ', ', '.join(lang_bits) if lang_bits else None),
            labeled('Tóm tắt', profile.summary),
        ]
    )


def format_skills(
    skills: list[SkillEmbedInputDTO],
    proven_canonicals: set[str] | None = None,
) -> str | None:
    proven = {p.lower() for p in (proven_canonicals or set()) if p}
    bits: list[str] = []
    for skill in skills:
        label = skill_label(skill.name, skill.canonical)
        if not label:
            continue
        extra: list[str] = []
        if skill.months_of_experience is not None:
            extra.append(f'{skill.months_of_experience} tháng')
        key = (clean(skill.canonical) or clean(skill.name) or '').lower()
        if key and key in proven:
            extra.append('proven')
        if extra:
            bits.append(f'{label} ({", ".join(extra)})')
        else:
            bits.append(label)
    if not bits:
        return None
    return finish([labeled('Kỹ năng', ', '.join(bits))])


def format_work_experience(item: WorkExperienceEmbedInputDTO) -> str | None:
    if not clean(item.position) and not clean(item.company_name):
        return None
    duration = (
        f'Thời lượng: {item.duration_months} tháng'
        if item.duration_months is not None
        else None
    )
    header = join_header(
        [
            labeled('Vị trí', item.position) or '',
            labeled('Công ty', item.company_name) or '',
            labeled('Loại', item.employment_type) or '',
            duration or '',
        ]
    )
    skill_bits = [
        s
        for raw in item.skills_canonical or []
        if (s := skill_label(None, raw) or clean(raw))
    ]
    return finish(
        [
            header or None,
            labeled('Lĩnh vực', join_csv(item.domains)),
            labeled('Trọng tâm', join_csv(item.technical_focus)),
            labeled('Kỹ năng', ', '.join(skill_bits) if skill_bits else None),
            labeled('Mô tả', item.description),
            labeled('Trách nhiệm', item.responsibilities),
            labeled('Thành tựu', item.achievements),
            labeled('Bằng chứng', item.evidence_quote),
        ]
    )


def format_project(item: ProjectEmbedInputDTO) -> str | None:
    if not clean(item.name):
        return None
    duration = (
        f'Thời lượng: {item.duration_months} tháng'
        if item.duration_months is not None
        else None
    )
    header = join_header(
        [
            labeled('Dự án', item.name) or '',
            labeled('Vai trò', item.role) or '',
            duration or '',
        ]
    )
    skill_bits = [
        s
        for raw in item.skills_canonical or []
        if (s := skill_label(None, raw) or clean(raw))
    ]
    return finish(
        [
            header or None,
            labeled('Lĩnh vực', join_csv(item.domains)),
            labeled('Trọng tâm', join_csv(item.technical_focus)),
            labeled('Kỹ năng', ', '.join(skill_bits) if skill_bits else None),
            labeled('Mô tả', item.description),
            labeled('Trách nhiệm', item.responsibilities),
            labeled('Thành tựu', item.achievements),
            labeled('Bằng chứng', item.evidence_quote),
        ]
    )


def format_educations(items: list[EducationEmbedInputDTO]) -> str | None:
    lines: list[str | None] = []
    for edu in items:
        if not clean(edu.institution):
            continue
        core = join_header(
            [p for p in (clean(edu.degree), clean(edu.field_of_study)) if p],
            sep=', ',
        )
        body = f'{core} — {edu.institution.strip()}' if core else edu.institution.strip()
        extras: list[str] = []
        if edu.is_tech_major:
            extras.append('ngành kỹ thuật')
        if edu.gpa is not None:
            scale = f'/{edu.gpa_scale}' if edu.gpa_scale is not None else ''
            extras.append(f'GPA {edu.gpa}{scale}')
        suffix = f' ({", ".join(extras)})' if extras else ''
        note = f' — {edu.description.strip()}' if clean(edu.description) else ''
        lines.append(f'Học vấn: {body}{suffix}{note}')
    return finish(lines)


def format_certificates(items: list[CertificateEmbedInputDTO]) -> str | None:
    lines: list[str | None] = []
    for cert in items:
        name = clean(cert.name)
        if not name:
            continue
        extras = [
            p
            for p in (clean(cert.issuing_organization), clean(cert.credibility_tier))
            if p
        ]
        extra = f' ({", ".join(extras)})' if extras else ''
        note = f' — {cert.description.strip()}' if clean(cert.description) else ''
        lines.append(f'Chứng chỉ: {name}{extra}{note}')
    return finish(lines)
