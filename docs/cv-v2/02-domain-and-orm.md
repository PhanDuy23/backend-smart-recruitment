# Phase 2+3 — Domain Entities, Value Objects & ORM Models

## 1. Cập nhật `EmploymentType` StrEnum

**File:** `src/modules/cv/domain/enums.py`

```python
# Trước
class EmploymentType(StrEnum):
    FULL_TIME  = 'full_time'
    PART_TIME  = 'part_time'
    CONTRACT   = 'contract'
    INTERNSHIP = 'internship'
    FREELANCE  = 'freelance'

# Sau (đồng bộ với DB sau migration)
class EmploymentType(StrEnum):
    FULL_TIME  = 'FULL_TIME'
    PART_TIME  = 'PART_TIME'
    CONTRACT   = 'CONTRACT'
    INTERNSHIP = 'INTERNSHIP'
    FREELANCE  = 'FREELANCE'
```

> Thay đổi này chỉ thực hiện **sau khi** chạy migration `h01_cv_structured_v2_columns.py`.

---

## 2. Value Objects mới

**File:** `src/modules/cv/domain/value_objects.py` (hiện tại trống)

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class DepthEvaluation:
    """LLM rubric đánh giá chiều sâu kỹ thuật của một mục work/project."""
    technical_complexity_score: int   # 1–5
    impact_score: int                 # 1–5
    ownership_level: str              # "Feature Owner" | "Core Contributor" | "Contributor" | ...
    evidence_quote: str               # Trích dẫn từ CV làm bằng chứng


@dataclass(frozen=True)
class ExperienceStats:
    """Tổng hợp thâm niên và ngữ cảnh nghề nghiệp toàn CV."""
    total_formal_exp_months: int
    total_internship_months: int
    avg_tenure_months: float
    domains: list[str]
    technical_focus: list[str]


@dataclass(frozen=True)
class ProvenSkill:
    """Kỹ năng có bằng chứng thực tế trong work/project."""
    canonical: str
    total_months_used: int
    work_exp_count: int
    project_count: int


@dataclass(frozen=True)
class RedFlags:
    """Tín hiệu rủi ro phát hiện từ CV."""
    job_hopping_detected: bool
    employment_gaps_months: int
    keyword_stuffing_ratio: float     # 0.0 – 1.0
```

---

## 3. Cập nhật Domain Entities

### 3.1 `WorkExperience`

**File:** `src/modules/cv/domain/entities/work_experience.py`

```python
# thêm import
from modules.cv.domain.value_objects import DepthEvaluation

# thêm fields vào class
duration_months: int | None = None
skills_canonical: list[str] = field(default_factory=list)
domains: list[str] = field(default_factory=list)
technical_focus: list[str] = field(default_factory=list)
depth_evaluation: DepthEvaluation | None = None
```

### 3.2 `Project`

**File:** `src/modules/cv/domain/entities/project.py`

```python
from modules.cv.domain.value_objects import DepthEvaluation

duration_months: int | None = None
has_public_repo: bool = False
skills_canonical: list[str] = field(default_factory=list)
domains: list[str] = field(default_factory=list)
technical_focus: list[str] = field(default_factory=list)
depth_evaluation: DepthEvaluation | None = None
```

### 3.3 `Education`

**File:** `src/modules/cv/domain/entities/education.py`

```python
is_tech_major: bool = False
gpa_scale: float | None = None
```

### 3.4 `Certificate`

**File:** `src/modules/cv/domain/entities/certificate.py`

```python
credibility_tier: str | None = None
# allowed: 'industry_recognized' | 'course_completion' | 'other'
```

### 3.5 `Skill`

**File:** `src/modules/cv/domain/entities/skill.py`

```python
canonical: str | None = None
```

### 3.6 `Cv`

**File:** `src/modules/cv/domain/entities/cv.py`

```python
from modules.cv.domain.value_objects import ExperienceStats, ProvenSkill, RedFlags

experience_stats: ExperienceStats | None = None
proven_skills: list[ProvenSkill] = field(default_factory=list)
red_flags: RedFlags | None = None
```

---

## 4. Cập nhật ORM Models

Pattern chung cho tất cả models: thêm columns → cập nhật `to_entity()` → cập nhật `from_entity()`.

### 4.1 `WorkExperienceModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/work_experience.py`

**Thêm columns:**
```python
from sqlalchemy.dialects.postgresql import JSONB

duration_months: Mapped[int | None] = mapped_column(nullable=True)
skills_canonical: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
domains: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
technical_focus: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
depth_evaluation: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
```

**`to_entity()` — thêm vào return:**
```python
import dataclasses
from modules.cv.domain.value_objects import DepthEvaluation

depth = DepthEvaluation(**self.depth_evaluation) if self.depth_evaluation else None
return WorkExperience(
    # ... fields cũ ...
    duration_months=self.duration_months,
    skills_canonical=self.skills_canonical or [],
    domains=self.domains or [],
    technical_focus=self.technical_focus or [],
    depth_evaluation=depth,
)
```

**`from_entity()` — thêm vào return:**
```python
duration_months=entity.duration_months,
skills_canonical=entity.skills_canonical,
domains=entity.domains,
technical_focus=entity.technical_focus,
depth_evaluation=(
    dataclasses.asdict(entity.depth_evaluation)
    if entity.depth_evaluation else None
),
```

### 4.2 `ProjectModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/project.py`

**Thêm columns:**
```python
duration_months: Mapped[int | None] = mapped_column(nullable=True)
has_public_repo: Mapped[bool] = mapped_column(nullable=False, default=False)
skills_canonical: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
domains: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
technical_focus: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
depth_evaluation: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
```

Pattern `to_entity()` / `from_entity()` tương tự `WorkExperienceModel`.
`has_public_repo` là `bool` đơn giản — không cần deserialize.

### 4.3 `EducationModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/education.py`

```python
is_tech_major: Mapped[bool] = mapped_column(nullable=False, default=False)
gpa_scale: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
```

### 4.4 `CertificateModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/certificate.py`

```python
credibility_tier: Mapped[str | None] = mapped_column(String(30), nullable=True)
```

### 4.5 `SkillModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/skill.py`

```python
canonical: Mapped[str | None] = mapped_column(String(100), nullable=True)
```

### 4.6 `CvModel`

**File:** `src/modules/cv/infrastructure/persistence/models/tables/cv.py`

**Thêm columns:**
```python
experience_stats: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
proven_skills: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
red_flags: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
```

**`to_entity()` — thêm:**
```python
from modules.cv.domain.value_objects import ExperienceStats, ProvenSkill, RedFlags

exp_stats = ExperienceStats(**self.experience_stats) if self.experience_stats else None
proven = [ProvenSkill(**p) for p in (self.proven_skills or [])]
flags = RedFlags(**self.red_flags) if self.red_flags else None

return Cv(
    # ... fields cũ ...
    experience_stats=exp_stats,
    proven_skills=proven,
    red_flags=flags,
)
```

**`from_entity()` — thêm:**
```python
experience_stats=(
    dataclasses.asdict(entity.experience_stats)
    if entity.experience_stats else None
),
proven_skills=[dataclasses.asdict(p) for p in entity.proven_skills],
red_flags=(
    dataclasses.asdict(entity.red_flags)
    if entity.red_flags else None
),
```

---

## 5. Tóm tắt files cần chỉnh sửa

| File | Loại thay đổi |
|------|--------------|
| `domain/enums.py` | Đổi `EmploymentType` values sang SCREAMING_CASE |
| `domain/value_objects.py` | Thêm 4 value objects mới |
| `domain/entities/work_experience.py` | Thêm 5 fields |
| `domain/entities/project.py` | Thêm 6 fields |
| `domain/entities/education.py` | Thêm 2 fields |
| `domain/entities/certificate.py` | Thêm 1 field |
| `domain/entities/skill.py` | Thêm 1 field |
| `domain/entities/cv.py` | Thêm 3 fields |
| `persistence/models/tables/work_experience.py` | Thêm 5 columns + sửa to/from entity |
| `persistence/models/tables/project.py` | Thêm 6 columns + sửa to/from entity |
| `persistence/models/tables/education.py` | Thêm 2 columns + sửa to/from entity |
| `persistence/models/tables/certificate.py` | Thêm 1 column + sửa to/from entity |
| `persistence/models/tables/skill.py` | Thêm 1 column + sửa to/from entity |
| `persistence/models/tables/cv.py` | Thêm 3 columns + sửa to/from entity |
