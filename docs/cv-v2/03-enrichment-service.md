# Phase 4 — CvEnrichmentService

## Tổng quan

`CvEnrichmentService` là service Python thuần nhận một `CVProfile` vừa được trích xuất từ LLM và làm giàu thêm bằng cách tính toán tất cả các fields mà LLM không được phép tính:

```
GeminiCVSchema (LLM output)
    ↓  to_profile()
CVProfile (raw, chưa có computed fields)
    ↓  CvEnrichmentService.enrich()
CVProfile (đầy đủ, sẵn sàng lưu DB và scoring)
```

**File:** `src/modules/cv/application/services/cv_enrichment.py`

---

## 1. Interface

```python
from datetime import date, datetime, timezone
from modules.ai.extract.domain.cv_profile import CVProfile, WorkExperience, Project, Education, Certificate

class CvEnrichmentService:
    """Python-only enrichment — không gọi LLM, không gọi DB."""

    def __init__(
        self,
        synonym_dict: dict[str, str],          # name.lower() → canonical
        tech_majors: set[str],                 # tập chuyên ngành kỹ thuật
        recognized_certs: set[str],            # tập chứng chỉ industry-recognized
    ):
        self._synonyms = synonym_dict
        self._tech_majors = tech_majors
        self._recognized_certs = recognized_certs

    def enrich(self, profile: CVProfile, reference_date: date | None = None) -> CVProfile:
        """Tính toán và điền tất cả computed fields. Trả về profile mới (immutable)."""
        ref = reference_date or date.today()
        profile = self._calc_work_durations(profile, ref)
        profile = self._calc_project_durations(profile)
        profile = self._resolve_canonical_skills(profile)
        profile = self._classify_proven_skills(profile)
        profile = self._classify_tech_majors(profile)
        profile = self._infer_gpa_scales(profile)
        profile = self._classify_cert_tiers(profile)
        profile = self._calc_experience_stats(profile)
        profile = self._detect_red_flags(profile, ref)
        return profile
```

---

## 2. Từng bước tính toán

### 2.1 `_calc_work_durations`

```python
def _calc_work_durations(self, profile: CVProfile, ref: date) -> CVProfile:
    updated = []
    for w in profile.work_experiences:
        end = ref if w.is_current else (w.end_date or ref)
        start = w.start_date
        months = (
            (end.year - start.year) * 12 + (end.month - start.month)
            if start else None
        )
        updated.append(dataclasses.replace(w, duration_months=months))
    return dataclasses.replace(profile, work_experiences=updated)
```

### 2.2 `_calc_project_durations`

```python
def _calc_project_durations(self, profile: CVProfile) -> CVProfile:
    updated = []
    for p in profile.projects:
        months = None
        if p.start_date and p.end_date:
            months = (
                (p.end_date.year - p.start_date.year) * 12
                + (p.end_date.month - p.start_date.month)
            )
        has_repo = bool(p.github_url or p.project_url)
        updated.append(dataclasses.replace(p, duration_months=months, has_public_repo=has_repo))
    return dataclasses.replace(profile, projects=updated)
```

### 2.3 `_resolve_canonical_skills`

Tra `synonym_dict` để gán `canonical` cho từng skill trong `listed_skills`. Fallback về `name.lower()` nếu không có trong dict.

```python
def _resolve_canonical_skills(self, profile: CVProfile) -> CVProfile:
    updated = []
    for cv_skill in profile.skills:
        key = cv_skill.skill.name.lower()
        canonical = self._synonyms.get(key, key)
        updated_skill = dataclasses.replace(cv_skill.skill, canonical=canonical)
        updated.append(dataclasses.replace(cv_skill, skill=updated_skill))
    return dataclasses.replace(profile, skills=updated)
```

### 2.4 `_classify_proven_skills`

Tổng hợp `proven_skills` từ `skills_canonical` trong `work_experiences` và `projects`.

> **Lưu ý:** Bước này cần chạy **sau** khi `work_experiences` và `projects` đã có `skills_canonical`. `skills_canonical` cho work/project được điền bởi LLM (xem Phase 5 — `04-extraction-pipeline.md`).

```python
def _classify_proven_skills(self, profile: CVProfile) -> CVProfile:
    # canonical → {total_months, work_exp_count, project_count}
    acc: dict[str, dict] = {}

    for w in profile.work_experiences:
        months = w.duration_months or 0
        for c in (w.skills_canonical or []):
            rec = acc.setdefault(c, {'total_months_used': 0, 'work_exp_count': 0, 'project_count': 0})
            rec['total_months_used'] += months
            rec['work_exp_count'] += 1

    for p in profile.projects:
        months = p.duration_months or 0
        for c in (p.skills_canonical or []):
            rec = acc.setdefault(c, {'total_months_used': 0, 'work_exp_count': 0, 'project_count': 0})
            rec['total_months_used'] += months
            rec['project_count'] += 1

    proven = [
        ProvenSkill(canonical=c, **data)
        for c, data in acc.items()
    ]
    return dataclasses.replace(profile, proven_skills=proven)
```

### 2.5 `_classify_tech_majors`

```python
def _classify_tech_majors(self, profile: CVProfile) -> CVProfile:
    updated = []
    for edu in profile.educations:
        is_tech = (
            (edu.field_of_study or '').lower() in self._tech_majors
            or (edu.degree or '').lower() in self._tech_majors
        )
        updated.append(dataclasses.replace(edu, is_tech_major=is_tech))
    return dataclasses.replace(profile, educations=updated)
```

**Danh sách `tech_majors` gợi ý** (đặt trong `src/shared/data/tech_majors.json`):
```json
[
  "software engineering", "computer science", "information technology",
  "computer engineering", "data science", "artificial intelligence",
  "cybersecurity", "information systems", "electronics",
  "telecommunications", "kỹ thuật phần mềm", "khoa học máy tính",
  "công nghệ thông tin", "kỹ thuật máy tính", "hệ thống thông tin"
]
```

### 2.6 `_infer_gpa_scales`

```python
def _infer_gpa_scales(self, profile: CVProfile) -> CVProfile:
    updated = []
    for edu in profile.educations:
        scale = None
        if edu.gpa is not None:
            gpa_val = float(edu.gpa)
            if gpa_val <= 4.0:
                scale = 4.0
            elif gpa_val <= 10.0:
                scale = 10.0
        updated.append(dataclasses.replace(edu, gpa_scale=scale))
    return dataclasses.replace(profile, educations=updated)
```

### 2.7 `_classify_cert_tiers`

```python
def _classify_cert_tiers(self, profile: CVProfile) -> CVProfile:
    updated = []
    for cert in profile.certificates:
        name_lower = (cert.name or '').lower()
        if any(r in name_lower for r in self._recognized_certs):
            tier = 'industry_recognized'
        elif cert.issuing_organization:
            tier = 'course_completion'
        else:
            tier = 'other'
        updated.append(dataclasses.replace(cert, credibility_tier=tier))
    return dataclasses.replace(profile, certificates=updated)
```

**Danh sách `recognized_certs` gợi ý** (đặt trong `src/shared/data/recognized_certs.json`):
```json
[
  "aws certified", "google cloud", "azure", "cka", "ckad",
  "pmp", "cissp", "comptia", "oracle certified", "salesforce",
  "toeic", "toefl", "ielts", "jlpt"
]
```

### 2.8 `_calc_experience_stats`

```python
def _calc_experience_stats(self, profile: CVProfile) -> CVProfile:
    formal_types = {'FULL_TIME', 'CONTRACT', 'FREELANCE'}
    internship_types = {'INTERNSHIP', 'PART_TIME'}

    formal_months = sum(
        w.duration_months or 0
        for w in profile.work_experiences
        if (w.employment_type or '').upper() in formal_types
    )
    internship_months = sum(
        w.duration_months or 0
        for w in profile.work_experiences
        if (w.employment_type or '').upper() in internship_types
    )
    past_jobs = [w for w in profile.work_experiences if not w.is_current]
    avg_tenure = (
        sum(w.duration_months or 0 for w in past_jobs) / len(past_jobs)
        if past_jobs else 0.0
    )

    all_domains = []
    all_focus = []
    for w in profile.work_experiences:
        all_domains.extend(w.domains or [])
        all_focus.extend(w.technical_focus or [])
    for p in profile.projects:
        all_domains.extend(p.domains or [])
        all_focus.extend(p.technical_focus or [])

    # Dedup, giữ thứ tự xuất hiện
    seen_d: set[str] = set()
    domains = [x for x in all_domains if not (x in seen_d or seen_d.add(x))]
    seen_f: set[str] = set()
    focus = [x for x in all_focus if not (x in seen_f or seen_f.add(x))]

    stats = ExperienceStats(
        total_formal_exp_months=formal_months,
        total_internship_months=internship_months,
        avg_tenure_months=round(avg_tenure, 1),
        domains=domains,
        technical_focus=focus,
    )
    return dataclasses.replace(profile, experience_stats=stats)
```

### 2.9 `_detect_red_flags`

```python
def _detect_red_flags(self, profile: CVProfile, ref: date) -> CVProfile:
    three_years_ago = date(ref.year - 3, ref.month, ref.day)

    # Job hopping: ≥ 2 công ty với duration < 12 tháng trong 3 năm gần nhất
    short_jobs = [
        w for w in profile.work_experiences
        if (w.start_date and w.start_date >= three_years_ago)
        and (w.duration_months or 12) < 12
    ]
    job_hopping = len(short_jobs) >= 2

    # Khoảng trống: sort work_experiences theo start_date, tính gaps
    sorted_jobs = sorted(
        [w for w in profile.work_experiences if w.start_date and not w.is_current],
        key=lambda w: w.start_date,
    )
    total_gap = 0
    for i in range(1, len(sorted_jobs)):
        prev_end = sorted_jobs[i - 1].end_date
        curr_start = sorted_jobs[i].start_date
        if prev_end and curr_start and curr_start > prev_end:
            gap_months = (
                (curr_start.year - prev_end.year) * 12
                + (curr_start.month - prev_end.month)
            )
            if gap_months > 1:   # bỏ qua gaps ≤ 1 tháng
                total_gap += gap_months

    # Keyword stuffing: tỉ lệ listed_skills không có trong proven_skills
    proven_canonicals = {p.canonical for p in (profile.proven_skills or [])}
    listed = profile.skills or []
    if listed:
        unproven = sum(
            1 for s in listed
            if getattr(s.skill, 'canonical', None) not in proven_canonicals
        )
        stuffing_ratio = round(unproven / len(listed), 2)
    else:
        stuffing_ratio = 0.0

    flags = RedFlags(
        job_hopping_detected=job_hopping,
        employment_gaps_months=total_gap,
        keyword_stuffing_ratio=stuffing_ratio,
    )
    return dataclasses.replace(profile, red_flags=flags)
```

---

## 3. Data files cần tạo

| File | Mô tả |
|------|-------|
| `src/shared/data/skill_synonyms.json` | `{"postgres": "postgresql", "c#": "csharp", "reactjs": "react", ...}` |
| `src/shared/data/tech_majors.json` | Danh sách tên ngành kỹ thuật (lowercase) |
| `src/shared/data/recognized_certs.json` | Danh sách prefix chứng chỉ uy tín (lowercase) |

---

## 4. Backfill dữ liệu cũ

Sau khi deploy, chạy script để enrich lại tất cả CV đã có:

**File:** `scripts/backfill_cv_enrichment.py`

```python
# Pseudo-code
async def backfill():
    service = CvEnrichmentService(synonyms, tech_majors, recognized_certs)
    async for cv_profile in load_all_cv_profiles():
        enriched = service.enrich(cv_profile)
        await save_cv_profile(enriched)
```

Chạy off-peak, batch size 100, có retry và logging.
