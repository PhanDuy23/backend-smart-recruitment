# Phase 1 — DB Migration

## Tổng quan

Migration này thêm các cột hỗ trợ `cv_structured` vào 6 bảng hiện có.

> **Cập nhật 2026-12-02 (đã xác minh):** Mục "migrate enum `employment_type`" dưới đây
> **không cần thiết nữa** — PostgreSQL ENUM `employmenttype` vốn đã có label
> SCREAMING_CASE ngay từ migration `3640515d393f_add_cv_module_tables`
> (SQLAlchemy `Enum(EmploymentType)` lưu theo member NAME, không phải value).
> Việc còn thiếu chỉ là đổi **value** của `EmploymentType` StrEnum trong
> `modules/cv/domain/enums.py` sang SCREAMING_CASE (đã làm) và `GeminiCVSchema`
> trả `FULL_TIME` (đã làm). Không cần `ALTER TYPE ... RENAME VALUE`.

Tên migration file gợi ý: `h01_cv_structured_v2_columns.py`

---

## 1. Migrate enum `employment_type` (ĐÃ HOÀN THÀNH — không cần rename)

### Hiện trạng

Bảng `work_experiences` dùng PostgreSQL ENUM `employmenttype` với các label **lowercase**:
```
full_time | part_time | contract | internship | freelance
```

Enum này được tạo ngầm bởi SQLAlchemy `Enum(EmploymentType)` từ `StrEnum` định nghĩa trong `modules/cv/domain/enums.py`.

### Mục tiêu

Đổi sang **SCREAMING_CASE** để thống nhất với toàn bộ enum khác trong hệ thống (`cvstatus`, `cvprocessingstatus`, `skilltype`...):
```
FULL_TIME | PART_TIME | CONTRACT | INTERNSHIP | FREELANCE
```

### Cách migrate an toàn (rename values)

PostgreSQL không có `ALTER TYPE ... RENAME VALUE` trước version 10. Từ v10 trở đi dùng:

```sql
ALTER TYPE employmenttype RENAME VALUE 'full_time'   TO 'FULL_TIME';
ALTER TYPE employmenttype RENAME VALUE 'part_time'   TO 'PART_TIME';
ALTER TYPE employmenttype RENAME VALUE 'contract'    TO 'CONTRACT';
ALTER TYPE employmenttype RENAME VALUE 'internship'  TO 'INTERNSHIP';
ALTER TYPE employmenttype RENAME VALUE 'freelance'   TO 'FREELANCE';
```

> **Không cần** xóa và tạo lại enum. `RENAME VALUE` sửa trực tiếp catalog, không ảnh hưởng dữ liệu đang có.

### Alembic snippet

```python
def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'full_time'  TO 'FULL_TIME'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'part_time'  TO 'PART_TIME'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'contract'   TO 'CONTRACT'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'internship' TO 'INTERNSHIP'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'freelance'  TO 'FREELANCE'")

def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'FULL_TIME'  TO 'full_time'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'PART_TIME'  TO 'part_time'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'CONTRACT'   TO 'contract'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'INTERNSHIP' TO 'internship'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'FREELANCE'  TO 'freelance'")
```

> **Lưu ý:** Chạy trong `autocommit_block` vì `ALTER TYPE` không thể chạy trong transaction.

---

## 2. Thêm cột mới vào `work_experiences`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `duration_months` | `INTEGER` | YES | NULL | Python tính từ `start_date`/`end_date` |
| `skills_canonical` | `JSONB` | NO | `'[]'` | List canonical skill names từ work này |
| `domains` | `JSONB` | NO | `'[]'` | Domains LLM phân loại (vd: `["Fintech"]`) |
| `technical_focus` | `JSONB` | NO | `'[]'` | Focus kỹ thuật (vd: `["api_design"]`) |
| `depth_evaluation` | `JSONB` | YES | NULL | LLM rubric: complexity, impact, ownership |

```python
_WORK_EXP = 'work_experiences'

op.add_column(_WORK_EXP, sa.Column('duration_months', sa.Integer(), nullable=True))
op.add_column(_WORK_EXP, sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
op.add_column(_WORK_EXP, sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
op.add_column(_WORK_EXP, sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
op.add_column(_WORK_EXP, sa.Column('depth_evaluation', JSONB(), nullable=True))

op.create_index(
    'idx_work_experiences_skills_canonical',
    _WORK_EXP, ['skills_canonical'],
    postgresql_using='gin',
)
```

### Cấu trúc `depth_evaluation` JSONB

```json
{
  "technical_complexity_score": 4,
  "impact_score": 4,
  "ownership_level": "Feature Owner",
  "evidence_quote": "Cải thiện hiệu năng API 60%..."
}
```

---

## 3. Thêm cột mới vào `projects`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `duration_months` | `INTEGER` | YES | NULL | Python tính |
| `has_public_repo` | `BOOLEAN` | NO | `FALSE` | Python: `github_url OR project_url IS NOT NULL` |
| `skills_canonical` | `JSONB` | NO | `'[]'` | Canonical skills dùng trong project |
| `domains` | `JSONB` | NO | `'[]'` | Domains của project |
| `technical_focus` | `JSONB` | NO | `'[]'` | Focus kỹ thuật |
| `depth_evaluation` | `JSONB` | YES | NULL | LLM rubric |

```python
_PROJECTS = 'projects'

op.add_column(_PROJECTS, sa.Column('duration_months', sa.Integer(), nullable=True))
op.add_column(_PROJECTS, sa.Column('has_public_repo', sa.Boolean(), nullable=False, server_default='false'))
op.add_column(_PROJECTS, sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
op.add_column(_PROJECTS, sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
op.add_column(_PROJECTS, sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
op.add_column(_PROJECTS, sa.Column('depth_evaluation', JSONB(), nullable=True))

op.create_index(
    'idx_projects_skills_canonical',
    _PROJECTS, ['skills_canonical'],
    postgresql_using='gin',
)
```

---

## 4. Thêm cột mới vào `educations`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `is_tech_major` | `BOOLEAN` | NO | `FALSE` | Python: tra danh sách ngành kỹ thuật |
| `gpa_scale` | `NUMERIC(4,1)` | YES | NULL | Python suy ra từ giá trị GPA (`≤4.0` → 4.0, `≤10.0` → 10.0) |

```python
_EDUCATIONS = 'educations'

op.add_column(_EDUCATIONS, sa.Column('is_tech_major', sa.Boolean(), nullable=False, server_default='false'))
op.add_column(_EDUCATIONS, sa.Column('gpa_scale', sa.Numeric(4, 1), nullable=True))
```

---

## 5. Thêm cột mới vào `certificates`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `credibility_tier` | `VARCHAR(30)` | YES | NULL | Python phân loại: `industry_recognized` / `course_completion` / `other` |

```python
_CERTS = 'certificates'

op.add_column(_CERTS, sa.Column('credibility_tier', sa.String(30), nullable=True))
op.create_check_constraint(
    'ck_certificates_credibility_tier',
    _CERTS,
    "credibility_tier IN ('industry_recognized', 'course_completion', 'other')",
)
```

---

## 6. Thêm cột mới vào `skills`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `canonical` | `VARCHAR(100)` | YES | NULL | Tên chuẩn hóa, tra từ synonym dictionary |

```python
_SKILLS = 'skills'

op.add_column(_SKILLS, sa.Column('canonical', sa.String(100), nullable=True))
op.create_index('idx_skills_canonical', _SKILLS, ['canonical'])
```

---

## 7. Thêm cột mới vào `cvs`

| Cột | Kiểu | Nullable | Default | Mô tả |
|-----|------|----------|---------|-------|
| `final_score` | `NUMERIC` | YES | NULL | Điểm tổng chấm CV theo JD (sort/filter). |
| `score` | `JSONB` | YES | NULL | Breakdown `ScoringResult` — chỉ API detail. |
| `cv_structured_json` | `JSONB` | YES | NULL | Snapshot enriched (audit/export). **Scoring runtime** đọc từ `cvs` + bảng con (`work_experiences`, `projects`, …) qua `CvScoringOrchestrator`, không chỉ cột này. |
| `experience_stats` | `JSONB` | YES | NULL | Tổng hợp thâm niên, domains, focus |
| `proven_skills` | `JSONB` | NO | `'[]'` | Skills có bằng chứng trong work/project |
| `red_flags` | `JSONB` | YES | NULL | Job hopping, gaps, keyword stuffing |

```python
_CVS = 'cvs'

op.add_column(_CVS, sa.Column('cv_structured_json', JSONB(), nullable=True))
op.add_column(_CVS, sa.Column('experience_stats', JSONB(), nullable=True))
op.add_column(_CVS, sa.Column('proven_skills', JSONB(), nullable=False, server_default='[]'))
op.add_column(_CVS, sa.Column('red_flags', JSONB(), nullable=True))
```

### Cấu trúc JSONB

**`experience_stats`:**
```json
{
  "total_formal_exp_months": 54,
  "total_internship_months": 6,
  "avg_tenure_months": 27.0,
  "domains": ["Fintech", "HRTech"],
  "technical_focus": ["api_design", "database_optimization"]
}
```

**`proven_skills`** (array):
```json
[
  { "canonical": "csharp",     "total_months_used": 77, "work_exp_count": 1, "project_count": 2 },
  { "canonical": "postgresql", "total_months_used": 77, "work_exp_count": 1, "project_count": 1 }
]
```

**`red_flags`:**
```json
{
  "job_hopping_detected": false,
  "employment_gaps_months": 0,
  "keyword_stuffing_ratio": 0.05
}
```

---

## 8. File migration hoàn chỉnh (template)

```python
"""CV structured v2 columns.

Revision ID: h01_cv_structured_v2_columns
Revises: g01b3e72dc40
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'h01_cv_structured_v2_columns'
down_revision = 'g01b3e72dc40'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── 1. Migrate employment_type enum ───────────────────────────────────────
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'full_time'  TO 'FULL_TIME'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'part_time'  TO 'PART_TIME'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'contract'   TO 'CONTRACT'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'internship' TO 'INTERNSHIP'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'freelance'  TO 'FREELANCE'")

    # ── 2. work_experiences ───────────────────────────────────────────────────
    op.add_column('work_experiences', sa.Column('duration_months', sa.Integer(), nullable=True))
    op.add_column('work_experiences', sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('depth_evaluation', JSONB(), nullable=True))
    op.create_index('idx_work_experiences_skills_canonical', 'work_experiences', ['skills_canonical'], postgresql_using='gin')

    # ── 3. projects ───────────────────────────────────────────────────────────
    op.add_column('projects', sa.Column('duration_months', sa.Integer(), nullable=True))
    op.add_column('projects', sa.Column('has_public_repo', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('projects', sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('depth_evaluation', JSONB(), nullable=True))
    op.create_index('idx_projects_skills_canonical', 'projects', ['skills_canonical'], postgresql_using='gin')

    # ── 4. educations ─────────────────────────────────────────────────────────
    op.add_column('educations', sa.Column('is_tech_major', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('educations', sa.Column('gpa_scale', sa.Numeric(4, 1), nullable=True))

    # ── 5. certificates ───────────────────────────────────────────────────────
    op.add_column('certificates', sa.Column('credibility_tier', sa.String(30), nullable=True))
    op.create_check_constraint(
        'ck_certificates_credibility_tier', 'certificates',
        "credibility_tier IN ('industry_recognized', 'course_completion', 'other')",
    )

    # ── 6. skills ─────────────────────────────────────────────────────────────
    op.add_column('skills', sa.Column('canonical', sa.String(100), nullable=True))
    op.create_index('idx_skills_canonical', 'skills', ['canonical'])

    # ── 7. cvs ────────────────────────────────────────────────────────────────
    op.add_column('cvs', sa.Column('cv_structured_json', JSONB(), nullable=True))
    op.add_column('cvs', sa.Column('experience_stats', JSONB(), nullable=True))
    op.add_column('cvs', sa.Column('proven_skills', JSONB(), nullable=False, server_default='[]'))
    op.add_column('cvs', sa.Column('red_flags', JSONB(), nullable=True))


def downgrade() -> None:
    # cvs
    op.drop_column('cvs', 'red_flags')
    op.drop_column('cvs', 'proven_skills')
    op.drop_column('cvs', 'experience_stats')
    op.drop_column('cvs', 'cv_structured_json')
    # skills
    op.drop_index('idx_skills_canonical', 'skills')
    op.drop_column('skills', 'canonical')
    # certificates
    op.drop_constraint('ck_certificates_credibility_tier', 'certificates', type_='check')
    op.drop_column('certificates', 'credibility_tier')
    # educations
    op.drop_column('educations', 'gpa_scale')
    op.drop_column('educations', 'is_tech_major')
    # projects
    op.drop_index('idx_projects_skills_canonical', 'projects')
    op.drop_column('projects', 'depth_evaluation')
    op.drop_column('projects', 'technical_focus')
    op.drop_column('projects', 'domains')
    op.drop_column('projects', 'skills_canonical')
    op.drop_column('projects', 'has_public_repo')
    op.drop_column('projects', 'duration_months')
    # work_experiences
    op.drop_index('idx_work_experiences_skills_canonical', 'work_experiences')
    op.drop_column('work_experiences', 'depth_evaluation')
    op.drop_column('work_experiences', 'technical_focus')
    op.drop_column('work_experiences', 'domains')
    op.drop_column('work_experiences', 'skills_canonical')
    op.drop_column('work_experiences', 'duration_months')

    # Revert employment_type enum
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'FULL_TIME'  TO 'full_time'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'PART_TIME'  TO 'part_time'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'CONTRACT'   TO 'contract'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'INTERNSHIP' TO 'internship'")
        op.execute("ALTER TYPE employmenttype RENAME VALUE 'FREELANCE'  TO 'freelance'")
```

---

## Checklist trước khi chạy

- [ ] Backup database
- [ ] Kiểm tra PostgreSQL version ≥ 10 (yêu cầu `ALTER TYPE ... RENAME VALUE`)
- [ ] Chạy trên môi trường staging trước
- [ ] Sau khi migrate: cập nhật `EmploymentType` StrEnum trong `modules/cv/domain/enums.py` sang SCREAMING_CASE
- [ ] Backfill dữ liệu cũ bằng `CvEnrichmentService` (xem `03-enrichment-service.md`)
