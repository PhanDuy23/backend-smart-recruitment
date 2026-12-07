# Phase 6+7 — API & DTOs

## 1. DTOs cần cập nhật

### 1.1 `WorkExperienceDTO`

**File:** `src/modules/cv/presentation/dtos/work_experience.py`

```python
class WorkExperienceDTO(EntityResponseDTO):
    # ... fields hiện có ...
    duration_months: int | None = None
    skills_canonical: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    depth_evaluation: DepthEvaluationDTO | None = None
```

**DepthEvaluationDTO** (thêm vào `dtos/work_experience.py` hoặc file `dtos/common.py` riêng):

```python
class DepthEvaluationDTO(BaseModel):
    technical_complexity_score: int
    impact_score: int
    ownership_level: str
    evidence_quote: str
```

**Cập nhật `from_entity()`:**
```python
@classmethod
def from_entity(cls, e: WorkExperience) -> WorkExperienceDTO:
    depth = None
    if e.depth_evaluation:
        depth = DepthEvaluationDTO(
            technical_complexity_score=e.depth_evaluation.technical_complexity_score,
            impact_score=e.depth_evaluation.impact_score,
            ownership_level=e.depth_evaluation.ownership_level,
            evidence_quote=e.depth_evaluation.evidence_quote,
        )
    return cls(
        # ... fields cũ ...
        duration_months=e.duration_months,
        skills_canonical=e.skills_canonical,
        domains=e.domains,
        technical_focus=e.technical_focus,
        depth_evaluation=depth,
    )
```

### 1.2 `ProjectDTO`

**File:** `src/modules/cv/presentation/dtos/project.py`

```python
class ProjectDTO(EntityResponseDTO):
    # ... fields hiện có ...
    duration_months: int | None = None
    has_public_repo: bool = False
    skills_canonical: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    depth_evaluation: DepthEvaluationDTO | None = None
```

### 1.3 `EducationDTO`

**File:** `src/modules/cv/presentation/dtos/education.py`

```python
class EducationDTO(EntityResponseDTO):
    # ... fields hiện có ...
    is_tech_major: bool = False
    gpa_scale: float | None = None
```

### 1.4 `CertificateDTO`

**File:** `src/modules/cv/presentation/dtos/certificate.py`

```python
class CertificateDTO(EntityResponseDTO):
    # ... fields hiện có ...
    credibility_tier: str | None = None
```

### 1.5 `SkillDetailDTO`

**File:** `src/modules/cv/presentation/dtos/skill.py`

```python
class SkillDetailDTO(ResponseDTO):
    # ... fields hiện có ...
    canonical: str | None = None

@classmethod
def from_entities(cls, cv_skill: CvSkill, skill: Skill) -> SkillDetailDTO:
    return cls(
        # ... fields cũ ...
        canonical=skill.canonical,
    )
```

### 1.6 `CvDetailDTO`

**File:** `src/modules/cv/presentation/dtos/cv_detail.py`

```python
class ExperienceStatsDTO(BaseModel):
    total_formal_exp_months: int
    total_internship_months: int
    avg_tenure_months: float
    domains: list[str]
    technical_focus: list[str]


class ProvenSkillDTO(BaseModel):
    canonical: str
    total_months_used: int
    work_exp_count: int
    project_count: int


class RedFlagsDTO(BaseModel):
    job_hopping_detected: bool
    employment_gaps_months: int
    keyword_stuffing_ratio: float


class CvDetailDTO(EntityResponseDTO):
    # ... fields hiện có ...
    experience_stats: ExperienceStatsDTO | None = None
    proven_skills: list[ProvenSkillDTO] = Field(default_factory=list)
    red_flags: RedFlagsDTO | None = None
```

---

## 2. Cập nhật mapper `cv_list_dto_mapper.py`

**File:** `src/modules/cv/infrastructure/persistence/mappers/cv_list_dto_mapper.py`

Hàm `to_cv_detail_dto()` cần map thêm các fields mới từ entity sang DTO:

```python
def to_cv_detail_dto(cv: CvModel, levels, jd_match=None) -> CvDetailDTO:
    # ... mapping cũ ...

    exp_stats = None
    if cv.experience_stats:
        exp_stats = ExperienceStatsDTO(**cv.experience_stats)

    proven = [ProvenSkillDTO(**p) for p in (cv.proven_skills or [])]

    flags = None
    if cv.red_flags:
        flags = RedFlagsDTO(**cv.red_flags)

    return CvDetailDTO(
        # ... fields cũ ...
        experience_stats=exp_stats,
        proven_skills=proven,
        red_flags=flags,
        work_experiences=[WorkExperienceDTO.from_entity(w) for w in cv.work_experiences],
        educations=[EducationDTO.from_entity(e) for e in cv.educations],
        projects=[ProjectDTO.from_entity(p) for p in cv.projects],
        certificates=[CertificateDTO.from_entity(c) for c in cv.certificates],
        skills=[SkillDetailDTO.from_entities(cs, cs.skill) for cs in cv.cv_skills],
    )
```

---

## 3. API response thay đổi

Các endpoint hiện có **không đổi URL**. Response tự động mở rộng vì DTO thêm fields.

| Endpoint | Thay đổi response |
|----------|-------------------|
| `GET /cv/{id}` | `CvDetailDTO` thêm `experience_stats`, `proven_skills`, `red_flags`; các nested object thêm fields tương ứng |
| `GET /cv` (list) | `CvListSummaryDTO` — cân nhắc thêm `proven_skills` count hoặc top skills vào summary |
| `GET /cv/{id}/work-experiences` | `WorkExperienceDTO` thêm `duration_months`, `skills_canonical`, `depth_evaluation` |
| `GET /cv/{id}/projects` | `ProjectDTO` thêm `duration_months`, `has_public_repo`, `depth_evaluation` |

---

## 4. `CvListSummaryDTO` — cập nhật tùy chọn

**File:** `src/modules/cv/presentation/dtos/cv_list_summary.py`

Cân nhắc thêm vào summary response để hỗ trợ filter/sort phía frontend:

```python
class CvListSummaryDTO(BaseModel):
    # ... fields hiện có ...
    top_proven_skills: list[str] = Field(default_factory=list)
    # Top 5 canonical proven skills, hỗ trợ hiển thị badge nhanh
    total_formal_exp_months: int | None = None
    has_red_flags: bool = False
```

---

## 5. Partial update DTOs

**File:** `src/modules/cv/presentation/dtos/partial_update.py`

Các fields mới được tính toán tự động bởi `CvEnrichmentService` — **không expose qua partial update API**. Client không thể ghi đè `duration_months`, `proven_skills`, `red_flags` v.v.

Nếu cần HR chỉnh sửa thủ công `depth_evaluation`, cân nhắc endpoint riêng:
```
PATCH /cv/{id}/work-experiences/{work_id}/depth-evaluation
PATCH /cv/{id}/projects/{project_id}/depth-evaluation
```

---

## 6. Tóm tắt files cần chỉnh sửa

| File | Thay đổi |
|------|---------|
| `dtos/work_experience.py` | Thêm 5 fields + `DepthEvaluationDTO` |
| `dtos/project.py` | Thêm 6 fields |
| `dtos/education.py` | Thêm 2 fields |
| `dtos/certificate.py` | Thêm 1 field |
| `dtos/skill.py` | Thêm `canonical` |
| `dtos/cv_detail.py` | Thêm 3 fields + 3 nested DTOs mới |
| `dtos/cv_list_summary.py` | Thêm summary fields (tùy chọn) |
| `mappers/cv_list_dto_mapper.py` | Map các fields mới vào `to_cv_detail_dto()` |

---

## 7. Scoring fields (đã wire vào upload flow)

Sau `processing_status = COMPLETED`, `CvScoringOrchestrator` ghi điểm vào DB; API expose:

### `CvDetailDTO` (thêm)

| Trường | Kiểu | Mô tả |
|---|---|---|
| `final_score` | `float \| None` | Điểm tổng 0–100. `None` nếu chưa chấm. |
| `score` | `dict \| None` | Toàn bộ `ScoringResult` serialized — component scores, weights, penalty, reasons. |

### `CvListSummaryDTO` (thêm)

| Trường | Kiểu | Mô tả |
|---|---|---|
| `final_score` | `float \| None` | Điểm tổng. Dùng để sort/filter. |

### Sort option mới

`POST /api/v1/cvs/filter` chấp nhận thêm `sort.field = "final_score"`. CV chưa chấm xếp sau cùng (NULLS LAST).

Logic chấm điểm: `docs/socring/rule scoring.md`. API/frontend: `docs/socring/05-scoring-api.md`.

**Endpoints liên quan:** `GET /api/v1/cvs/{id}`, `POST /api/v1/cvs/filter` (`final_score` sort + list field), `GET /api/v1/recruitment-sessions/{identity}/cvs` (`final_score` trên item intake).
