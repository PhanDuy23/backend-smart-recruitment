"""Format JD sections for embedding — same labels as CV text."""

from __future__ import annotations

from typing import Any

from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.text.common import (
    clean,
    finish,
    join_csv,
    join_header,
    labeled,
    skill_label,
)


def _skill_item_label(item: str | dict[str, Any]) -> str | None:
    if isinstance(item, str):
        return skill_label(item, None)
    if not isinstance(item, dict):
        return None
    return skill_label(item.get('name'), item.get('canonical'))


def format_jd_description(inp: JdEmbedInputDTO) -> str | None:
    header = join_header(
        [
            labeled('Vị trí', inp.role) or '',
            labeled('Cấp bậc', inp.level) or '',
        ]
    )
    return finish(
        [
            header or None,
            labeled('Lĩnh vực', join_csv(inp.domains)),
            labeled('Trọng tâm', join_csv(inp.technical_focus)),
            labeled('Mô tả', inp.description),
        ]
    )


def format_jd_skills(inp: JdEmbedInputDTO) -> str | None:
    must = [
        s
        for item in (inp.must_have_skills or [])
        if (s := _skill_item_label(item))
    ]
    nice = [
        s
        for item in (inp.nice_to_have_skills or [])
        if (s := _skill_item_label(item))
    ]
    if not must and not nice:
        must = [s for item in inp.skills if (s := _skill_item_label(item))]
    return finish(
        [
            labeled('Kỹ năng yêu cầu', ', '.join(must) if must else None),
            labeled('Kỹ năng nên có', ', '.join(nice) if nice else None),
        ]
    )


def format_jd_requirements(inp: JdEmbedInputDTO) -> str | None:
    duration_bits: list[str] = []
    if inp.min_experience_months is not None and inp.min_experience_months > 0:
        duration_bits.append(f'Tối thiểu {inp.min_experience_months} tháng')
    if inp.max_experience_months is not None and inp.max_experience_months > 0:
        duration_bits.append(f'tối đa {inp.max_experience_months} tháng')
    duration = None
    if duration_bits:
        duration = duration_bits[0] + (
            f', {duration_bits[1]}' if len(duration_bits) > 1 else ''
        )
        duration = duration[0].upper() + duration[1:] + '.'

    education = inp.education or {}
    degree = clean(education.get('required_degree'))
    majors = join_csv(education.get('preferred_majors') or [])
    edu_bits: list[str] = []
    if degree and degree.lower() != 'none':
        edu_bits.append(degree)
    if majors:
        edu_bits.append(f'chuyên ngành ưu tiên: {majors}')
    edu_line = '; '.join(edu_bits) if edu_bits else None

    lang_bits: list[str] = []
    for lang in inp.languages or []:
        if not isinstance(lang, dict):
            continue
        name = clean(lang.get('language'))
        if not name:
            continue
        extras = [
            p
            for p in (clean(lang.get('requirement_type')), clean(lang.get('min_level')))
            if p and p != 'none'
        ]
        lang_bits.append(f'{name} ({", ".join(extras)})' if extras else name)

    certs = inp.certifications or {}
    required = join_csv(certs.get('required') or [])
    preferred = join_csv(certs.get('preferred') or [])
    return finish(
        [
            labeled('Kinh nghiệm', inp.required_experience),
            labeled('Thời lượng', duration.rstrip('.') if duration else None),
            labeled('Học vấn', edu_line),
            labeled('Ngôn ngữ', ', '.join(lang_bits) if lang_bits else None),
            labeled('Chứng chỉ yêu cầu', required),
            labeled('Chứng chỉ nên có', preferred),
        ]
    )
