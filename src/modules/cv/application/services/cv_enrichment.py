"""CvEnrichmentService — Python-only enrichment sau LLM extraction.

Nguyên tắc: LLM chỉ trích xuất dữ liệu thô; mọi phép tính ngày tháng,
chuẩn hóa tên kỹ năng, phát hiện rủi ro đều do Python thực hiện.
Xem docs/cv-v2/03-enrichment-service.md.
"""

from __future__ import annotations

import dataclasses
import json
import threading
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from modules.ai.extract.domain.cv_profile import CVProfile
from modules.cv.domain.value_objects import (
    ExperienceStats,
    ProvenSkill,
    RedFlags,
)
from shared.skill_canonical import resolve_skill_canonical

_SRC_ROOT = Path(__file__).resolve().parents[4]  # .../backend-smart-recruitment/src
_DATA_DIR = _SRC_ROOT / 'shared' / 'data'


@lru_cache(maxsize=1)
def _load_json(filename: str) -> object:
    with (_DATA_DIR / filename).open(encoding='utf-8') as handle:
        return json.load(handle)


def load_skill_synonyms() -> dict[str, str]:
    return dict(_load_json('skill_synonyms.json'))


_SYNONYMS_FILE = _DATA_DIR / 'skill_synonyms.json'
_synonyms_lock = threading.Lock()


def _add_synonym(key: str, canonical: str) -> None:
    """Ghi thêm entry vào skill_synonyms.json nếu key chưa tồn tại.

    Thread-safe; invalidate lru_cache sau khi ghi để lần sau đọc lại.
    """
    with _synonyms_lock:
        with _SYNONYMS_FILE.open(encoding='utf-8') as f:
            data: dict[str, str] = json.load(f)
        if key in data:
            return
        data[key] = canonical
        with _SYNONYMS_FILE.open('w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        _load_json.cache_clear()


def load_tech_majors() -> frozenset[str]:
    return frozenset(_load_json('tech_majors.json'))


def load_recognized_certs() -> frozenset[str]:
    return frozenset(_load_json('recognized_certs.json'))


def load_skill_categories() -> dict[str, str]:
    raw = dict(_load_json('skill_categories.json'))
    # strip the _comment key if present
    raw.pop('_comment', None)
    return raw


_FORMAL_TYPES = frozenset({'FULL_TIME', 'CONTRACT', 'FREELANCE'})
_INTERNSHIP_TYPES = frozenset({'INTERNSHIP', 'PART_TIME'})


def _months_between(start: datetime, end: datetime) -> int:
    """Số tháng giữa hai mốc (lấy trọn tháng)."""
    return (end.year - start.year) * 12 + (end.month - start.month)


def _as_utc(value: date | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime(value.year, value.month, value.day, tzinfo=UTC)


class CvEnrichmentService:
    """Tính toàn bộ các fields Python-computed cho một CVProfile."""

    def __init__(
        self,
        synonym_dict: dict[str, str] | None = None,
        tech_majors: frozenset[str] | None = None,
        recognized_certs: frozenset[str] | None = None,
        skill_categories: dict[str, str] | None = None,
    ) -> None:
        self._synonyms = synonym_dict or load_skill_synonyms()
        self._tech_majors = tech_majors or load_tech_majors()
        self._recognized_certs = recognized_certs or load_recognized_certs()
        self._categories = skill_categories or load_skill_categories()

    # ── Public API ────────────────────────────────────────────────────────────

    def enrich(
        self, profile: CVProfile, reference_date: date | None = None
    ) -> tuple[CVProfile, list[ProvenSkill], ExperienceStats, RedFlags]:
        """Tính và điền tất cả computed fields.

        Trả về tuple (profile_enriched, proven_skills, experience_stats,
        red_flags) để caller gán các giá trị tổng hợp lên Cv entity.
        """
        ref = _as_utc(reference_date) or datetime.now(UTC)

        work = self._enrich_work_experiences(profile, ref)
        projects = self._enrich_projects(profile)
        skills = self._enrich_skills(profile)
        educations = self._enrich_educations(profile)
        certificates = self._enrich_certificates(profile)
        proven = self._classify_proven_skills(work, projects)
        stats = self._calc_experience_stats(work, projects)
        flags = self._detect_red_flags(work, skills, proven, ref, stats)

        enriched = dataclasses.replace(
            profile,
            work_experiences=work,
            projects=projects,
            skills=skills,
            educations=educations,
            certificates=certificates,
        )
        return enriched, proven, stats, flags

    # ── Steps ─────────────────────────────────────────────────────────────────

    def _enrich_work_experiences(self, profile: CVProfile, ref: datetime):
        out = []
        for w in profile.work_experiences:
            start = _as_utc(w.start_date)
            if w.is_current or w.end_date is None:
                end = ref
            else:
                end = _as_utc(w.end_date) or ref
            duration = max(_months_between(start, end), 0) if start and end else None
            text = ' '.join(
                part
                for part in (w.description, w.responsibilities, w.achievements)
                if part
            )
            canonicals = self._merge_canonicals(
                getattr(w, 'skills_used', None), text
            )
            out.append(
                dataclasses.replace(
                    w,
                    duration_months=duration,
                    skills_canonical=canonicals,
                )
            )
        return out

    def _enrich_projects(self, profile: CVProfile):
        out = []
        for p in profile.projects:
            start = _as_utc(p.start_date)
            end = _as_utc(p.end_date)
            duration = (
                max(_months_between(start, end), 0)
                if start and end and start <= end
                else None
            )
            has_repo = bool(p.github_url or p.project_url)
            text = ' '.join(
                part
                for part in (p.description, p.responsibilities, p.achievements)
                if part
            )
            canonicals = self._merge_canonicals(
                getattr(p, 'skills_used', None), text
            )
            out.append(
                dataclasses.replace(
                    p,
                    duration_months=duration,
                    has_public_repo=has_repo,
                    skills_canonical=canonicals,
                )
            )
        return out

    def _enrich_skills(self, profile: CVProfile):
        """Gán canonical và skill_type cho Skill master records (case-insensitive).

        Thứ tự ưu tiên canonical:
          1. synonym dict (chắc chắn nhất)
          2. llm_canonical do Gemini gợi ý (fallback khi dict không có key)
          3. key.replace(' ', '_') (last resort)
        """
        out = []
        for cv_skill in profile.skills:
            skill = cv_skill.skill
            canonical = resolve_skill_canonical(
                skill.name or '', self._synonyms,
            ) or resolve_skill_canonical(
                skill.llm_canonical or '', self._synonyms,
            )
            category = self._categories.get(canonical, 'other')
            new_skill = dataclasses.replace(
                skill,
                canonical=canonical,
                skill_type=category,
            )
            out.append(dataclasses.replace(cv_skill, skill=new_skill))
        return out

    def _enrich_educations(self, profile: CVProfile):
        out = []
        for edu in profile.educations:
            field = (edu.field_of_study or '').strip().lower()
            degree = (edu.degree or '').strip().lower()
            is_tech = field in self._tech_majors or degree in self._tech_majors
            gpa_scale = None
            if edu.gpa is not None:
                gpa_val = float(edu.gpa)
                if gpa_val <= 4.0:
                    gpa_scale = 4.0
                elif gpa_val <= 10.0:
                    gpa_scale = 10.0
            out.append(
                dataclasses.replace(
                    edu, is_tech_major=is_tech, gpa_scale=gpa_scale
                )
            )
        return out

    def _enrich_certificates(self, profile: CVProfile):
        out = []
        for cert in profile.certificates:
            name_lower = (cert.name or '').lower()
            if any(prefix in name_lower for prefix in self._recognized_certs):
                tier = 'industry_recognized'
            elif cert.issuing_organization:
                tier = 'course_completion'
            else:
                tier = 'other'
            out.append(dataclasses.replace(cert, credibility_tier=tier))
        return out

    def _canonical_from_llm(self, used: list[str] | None) -> list[str]:
        """Chuẩn hóa tên kỹ năng raw do LLM nhận diện về canonical.

        Dùng cho skills_used trong work/project (chỉ có raw name, không có hint).
        Thứ tự: synonym dict → key.replace(' ', '_').
        Với flat skill list dùng _enrich_skills() có thêm llm_canonical hint.
        """
        out: list[str] = []
        seen: set[str] = set()
        for name in used or []:
            key = (name or '').strip()
            if not key:
                continue
            canonical = resolve_skill_canonical(key, self._synonyms)
            if canonical not in seen:
                out.append(canonical)
                seen.add(canonical)
        return out

    def _merge_canonicals(
        self, llm_used: list[str] | None, text: str
    ) -> list[str]:
        """LLM là nguồn chính; substring match bổ sung khi LLM bỏ sót."""
        canonicals = self._canonical_from_llm(llm_used)
        seen = set(canonicals)
        for extra in self._match_skills_in_text(text):
            if extra not in seen:
                canonicals.append(extra)
                seen.add(extra)
        return canonicals

    def _match_skills_in_text(self, text: str) -> list[str]:
        """Match các canonical đã biết vào text; thứ tự theo synonym dict."""
        if not text:
            return []
        lowered = text.lower()
        matched: list[str] = []
        seen: set[str] = set()
        for key, canonical in self._synonyms.items():
            if canonical in seen:
                continue
            if key in lowered:
                matched.append(canonical)
                seen.add(canonical)
        return matched

    def _classify_proven_skills(self, work, projects) -> list[ProvenSkill]:
        acc: dict[str, dict[str, int]] = {}

        for w in work:
            months = w.duration_months or 0
            for c in (w.skills_canonical or []):
                rec = acc.setdefault(
                    c,
                    {'total_months_used': 0, 'work_exp_count': 0, 'project_count': 0},
                )
                rec['total_months_used'] += months
                rec['work_exp_count'] += 1

        for p in projects:
            months = p.duration_months or 0
            for c in (p.skills_canonical or []):
                rec = acc.setdefault(
                    c,
                    {'total_months_used': 0, 'work_exp_count': 0, 'project_count': 0},
                )
                rec['total_months_used'] += months
                rec['project_count'] += 1

        return [ProvenSkill(canonical=c, **data) for c, data in acc.items()]

    def _calc_experience_stats(self, work, projects) -> ExperienceStats:
        formal_months = 0
        internship_months = 0
        for w in work:
            emp = (getattr(w, 'employment_type', '') or '').upper()
            months = w.duration_months or 0
            if emp in _FORMAL_TYPES:
                formal_months += months
            elif emp in _INTERNSHIP_TYPES:
                internship_months += months

        past_jobs = [w for w in work if not w.is_current]
        avg_tenure = (
            sum(w.duration_months or 0 for w in past_jobs) / len(past_jobs)
            if past_jobs
            else 0.0
        )

        domains: list[str] = []
        focus: list[str] = []
        for source in (*work, *projects):
            for d in (getattr(source, 'domains', None) or []):
                if d not in domains:
                    domains.append(d)
            for t in (getattr(source, 'technical_focus', None) or []):
                if t not in focus:
                    focus.append(t)

        return ExperienceStats(
            total_formal_exp_months=formal_months,
            total_internship_months=internship_months,
            avg_tenure_months=round(avg_tenure, 1),
            domains=tuple(domains),
            technical_focus=tuple(focus),
        )

    def _is_internship_work(self, work_item) -> bool:
        emp = (getattr(work_item, 'employment_type', '') or '')
        emp_value = getattr(emp, 'value', emp)
        if str(emp_value).upper() in _INTERNSHIP_TYPES:
            return True
        position = (getattr(work_item, 'position', '') or '').lower()
        return any(
            hint in position
            for hint in ('intern', 'thực tập', 'thuc tap')
        )

    def _detect_red_flags(self, work, skills, proven, ref, stats=None) -> RedFlags:
        three_years_ago = ref - timedelta(days=365 * 3)

        short_jobs = [
            w
            for w in work
            if not self._is_internship_work(w)
            and (_as_utc(w.start_date) and _as_utc(w.start_date) >= three_years_ago)
            and (w.duration_months is not None and w.duration_months < 12)
        ]
        formal_months = (
            stats.total_formal_exp_months
            if stats is not None
            else sum(
                (w.duration_months or 0)
                for w in work
                if not self._is_internship_work(w)
            )
        )
        job_hopping = len(short_jobs) >= 2 and formal_months >= 12

        sorted_jobs = sorted(
            [w for w in work if w.start_date and not w.is_current],
            key=lambda w: _as_utc(w.start_date),  # type: ignore[arg-type, return-value]
        )
        total_gap = 0
        for i in range(1, len(sorted_jobs)):
            prev_end = _as_utc(sorted_jobs[i - 1].end_date)
            curr_start = _as_utc(sorted_jobs[i].start_date)
            if prev_end and curr_start and curr_start > prev_end:
                gap = _months_between(prev_end, curr_start)
                if gap > 1:
                    total_gap += gap

        proven_canonicals = {p.canonical for p in proven}
        listed = skills or []
        if listed:
            unproven = 0
            for s in listed:
                canonical = getattr(s.skill, 'canonical', None)
                if canonical is None:
                    key = (s.skill.name or '').strip().lower()
                    canonical = self._synonyms.get(key, key.replace(' ', '_'))
                if canonical not in proven_canonicals:
                    unproven += 1
            stuffing_ratio = round(unproven / len(listed), 2)
        else:
            stuffing_ratio = 0.0

        return RedFlags(
            job_hopping_detected=job_hopping,
            employment_gaps_months=total_gap,
            keyword_stuffing_ratio=stuffing_ratio,
        )


# ── Snapshot builder ──────────────────────────────────────────────────────────

_WORK_KEEP = (
    'company_name', 'position', 'employment_type', 'location',
    'start_date', 'end_date', 'is_current', 'duration_months',
    'skills_canonical', 'domains', 'technical_focus',
    'depth_evaluation', 'description', 'responsibilities', 'achievements',
)
_PROJECT_KEEP = (
    'name', 'role', 'start_date', 'end_date', 'team_size',
    'duration_months', 'has_public_repo', 'skills_canonical',
    'domains', 'technical_focus', 'depth_evaluation',
    'description', 'responsibilities', 'achievements',
    'github_url', 'project_url',
)
_DATE_KEYS = ('start_date', 'end_date')


def _clean_section(item, keep) -> dict:
    d = dataclasses.asdict(item)
    out = {k: d.get(k) for k in keep if d.get(k) is not None}
    for key in _DATE_KEYS:
        if out.get(key) is not None:
            out[key] = out[key].isoformat()
    return out


def build_structured_json(
    enriched: CVProfile,
    proven: list[ProvenSkill],
    stats: ExperienceStats,
    flags: RedFlags,
) -> dict:
    """Build snapshot cv_structured_json để lưu vào cột JSONB của cvs."""
    stats_dict = dataclasses.asdict(stats)
    stats_dict['domains'] = list(stats_dict['domains'])
    stats_dict['technical_focus'] = list(stats_dict['technical_focus'])

    return {
        'experience_stats': stats_dict,
        'proven_skills': [dataclasses.asdict(p) for p in proven],
        'red_flags': dataclasses.asdict(flags),
        'work_experiences': [
            _clean_section(w, _WORK_KEEP) for w in enriched.work_experiences
        ],
        'projects': [
            _clean_section(p, _PROJECT_KEEP) for p in enriched.projects
        ],
    }
