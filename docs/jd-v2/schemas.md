# JD v2 — Request & Response Schemas

---

## Request Schemas

### CreateJdRequest / UpdateJdRequest (HM)

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `role` | `string` | ✓ (create) | 1–255 ký tự |
| `level` | `string` | | tối đa 50 ký tự |
| `workplace` | `WorkplaceDTO` | | xem bên dưới |
| `experience_range` | `ExperienceRangeDTO` | | xem bên dưới |
| `skills_config` | `SkillsConfigDTO` | | xem bên dưới |
| `domains` | `string[]` | | tối đa 20 phần tử |
| `technical_focus` | `string[]` | | tối đa 30 phần tử |
| `description` | `string` | | tối đa 20.000 ký tự |
| `education` | `EducationRequirementDTO` | | xem bên dưới |
| `languages` | `LanguageRequirementDTO[]` | | tối đa 10 phần tử |
| `certifications` | `CertificationsRequirementDTO` | | xem bên dưới |
| `scoring_weights` | `ScoringWeightsDTO` | | xem bên dưới |

> `UpdateJdRequest`: tất cả trường optional, bỏ qua trường không gửi, không có `benefits` / `contact_*` / `application_instructions`.

---

### HrRecruitmentInfoRequest (HR)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `benefits` | `string \| null` | tối đa 20.000 ký tự |
| `contact_email` | `string \| null` | tối đa 255 ký tự |
| `contact_phone` | `string \| null` | 7–15 chữ số, tối đa 30 ký tự |
| `application_instructions` | `string \| null` | tối đa 10.000 ký tự |

Ít nhất 1 trường phải có mặt trong body.

---

### UpdateStatusRequest (HR)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `status` | `HrTransitionStatus` | `COMPLETED` \| `APPROVED` \| `REJECTED` \| `REQUESTED_CHANGES` |
| `reason` | `string \| null` | Bắt buộc với REJECTED và REQUESTED_CHANGES, tối đa 2.000 ký tự |

---

## Nested DTOs

### WorkplaceDTO

```json
{
  "employment_type": "FULL_TIME | PART_TIME | INTERNSHIP | CONTRACT | FREELANCE | null",
  "work_mode": "ONSITE | HYBRID | REMOTE | null",
  "work_location": "string | null"
}
```

### ExperienceRangeDTO

```json
{
  "min_experience_months": 24,
  "max_experience_months": 48
}
```

Cả hai trường nullable, `>= 0`.

### SkillsConfigDTO

```json
{
  "must_have_skills": [
    {
      "name": "PostgreSQL",
      "canonical": "postgresql",
      "min_proficiency": "basic | working | strong | null"
    }
  ],
  "nice_to_have_skills": [
    {
      "name": "Redis",
      "canonical": "redis"
    }
  ]
}
```

`must_have_skills` tối đa 100, `nice_to_have_skills` tối đa 100. `name` và `canonical` 1–100 ký tự.

### EducationRequirementDTO

```json
{
  "required_degree": "none | college | bachelor | master | phd",
  "preferred_majors": ["Software Engineering"],
  "is_strict": false
}
```

### LanguageRequirementDTO

```json
{
  "language": "English",
  "requirement_type": "required | preferred_communication | preferred_reading | none",
  "min_level": "technical_reading | null"
}
```

### CertificationsRequirementDTO

```json
{
  "required": ["AWS Certified Developer"],
  "preferred": ["Google Professional Cloud Architect"]
}
```

### ScoringWeightsDTO

```json
{
  "tech_skills": 0.30,
  "experience_depth": 0.35,
  "domain_semantic": 0.15,
  "education": 0.10,
  "language_cert": 0.10
}
```

Mỗi trường trong khoảng `[0.0, 1.0]`.

Khi chấm CV (`CvScoringOrchestrator`): dùng object này **nếu** tổng các trường ≈ `1.0` (±0.01); ngược lại fallback preset theo `level` → `DEFAULT` (MIDDLE). Chi tiết: [rule scoring.md](../socring/rule%20scoring.md) Phụ lục B. Tên key `domain_semantic` map tới $S_{\text{domain}}$ rule-based (không embedding).

---

## Response Schema — JdResponse

```json
{
  "id": "uuid",
  "role": "Backend Developer",
  "level": "Middle",
  "workplace": { ...WorkplaceDTO... },
  "experience_range": { ...ExperienceRangeDTO... },
  "skills_config": {
    "must_have_skills": [ ...MustHaveSkillDTO... ],
    "nice_to_have_skills": [ ...NiceToHaveSkillDTO... ],
    "skills": ["PostgreSQL", "FastAPI", "Redis"]
  },
  "domains": ["Fintech"],
  "technical_focus": ["api_design"],
  "description": "...",
  "required_experience": "...",
  "benefits": "... | null",
  "education": { ...EducationRequirementDTO... },
  "languages": [ ...LanguageRequirementDTO... ],
  "certifications": { ...CertificationsRequirementDTO... },
  "scoring_weights": { ...ScoringWeightsDTO... },
  "contact_info": {
    "contact_email": "hr@company.com | null",
    "contact_phone": "+84... | null",
    "application_instructions": "... | null"
  },
  "status": "DRAFT | PENDING_COMPLETION | COMPLETED | APPROVED | REJECTED | REQUESTED_CHANGES",
  "parse_status": "PENDING | PARSED | VERIFIED_BY_HR | FAILED",
  "reason": "string | null",
  "created_by": "uuid",
  "created_at": "2026-11-29T07:30:00Z",
  "updated_at": "2026-11-29T07:35:00Z"
}
```

> `skills_config.skills` là flat list tổng hợp từ `must_have` + `nice_to_have` — giữ để tương thích với các component cũ hiển thị danh sách kỹ năng đơn giản.
