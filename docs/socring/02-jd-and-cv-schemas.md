# Lược đồ dữ liệu JD và CV

## 1. Nguyên tắc thiết kế

- Cả **JD** và **CV** đều được chuẩn hóa về JSON có kiểu dữ liệu rõ ràng (lưu trữ bằng `JSONB` trong PostgreSQL) trước khi chạy logic chấm điểm.
- **Không giao phép tính ngày tháng cho LLM.** LLM chỉ trích xuất chuỗi ngày (`YYYY-MM-DD` hoặc trạng thái `is_current`); backend Python tính số tháng kinh nghiệm, thời gian gắn bó trung bình và khoảng trống nghề nghiệp.
- **Tách kỹ năng tự khai và kỹ năng có bằng chứng.** Phân biệt `listed_skills` (liệt kê trong mục Skills) với `proven_skills` (xuất hiện kèm ngữ cảnh trong kinh nghiệm/dự án).
- **Chuẩn hóa tên kỹ năng (`canonical`).** Ánh xạ các biến thể (`Postgres` / `PostgreSQL`, `C#` / `.NET` / `ASP.NET Core`, `ReactJS` / `React`) về định danh chuẩn thống nhất giữa JD, CV và từ điển kỹ năng.

---

## 2. Schema JD (`jd_structured`)

Schema JD phân tách theo vai trò tạo/cập nhật:

| DTO | Vai trò | Mô tả |
|-----|---------|-------|
| `CreateJdRequest` | Hiring Manager | Tạo mới JD — không gồm phúc lợi/liên lạc |
| `UpdateJdRequest` | Hiring Manager | Cập nhật một phần JD (patch) |
| `AutoFillJdRequest` | Hiring Manager | Gửi mô tả thô để LLM tự điền các trường |
| `HrRecruitmentInfoRequest` | HR Manager | Bổ sung phúc lợi và thông tin liên lạc |
| `UpdateStatusRequest` | HR Manager | Chuyển trạng thái JD |

### 2.1 CreateJdRequest / UpdateJdRequest

`UpdateJdRequest` giống `CreateJdRequest` nhưng toàn bộ trường là optional (patch semantics), và phải có ít nhất một trường được gửi.

```json
{
  "role": "Backend Developer",
  "level": "Middle",
  "workplace": {
    "employment_type": "FULL_TIME",
    "work_mode": "HYBRID",
    "work_location": "Cầu Giấy, Hà Nội"
  },
  "experience_range": {
    "min_experience_months": 24,
    "max_experience_months": 48
  },
  "skills_config": {
    "must_have_skills": [
      {
        "name": "C#",
        "canonical": "csharp",
        "min_proficiency": "working"
      },
      {
        "name": ".NET Core",
        "canonical": "dotnet",
        "min_proficiency": "working"
      },
      {
        "name": "PostgreSQL",
        "canonical": "postgresql",
        "min_proficiency": "strong"
      }
    ],
    "nice_to_have_skills": [
      {
        "name": "Redis",
        "canonical": "redis"
      },
      {
        "name": "Docker",
        "canonical": "docker"
      }
    ]
  },
  "domains": ["Fintech", "SaaS"],
  "technical_focus": ["database_optimization", "api_design", "background_jobs"],
  "description": "Phát triển và tối ưu hệ thống RESTful API cốt lõi...",
  "education": {
    "required_degree": "bachelor",
    "preferred_majors": ["Software Engineering", "Computer Science"],
    "is_strict": false
  },
  "languages": [
    {
      "language": "English",
      "requirement_type": "preferred_reading",
      "min_level": "technical_reading"
    }
  ],
  "certifications": {
    "required": [],
    "preferred": ["AWS Certified Developer"]
  },
  "scoring_weights": {
    "tech_skills": 0.30,
    "experience_depth": 0.35,
    "domain_semantic": 0.15,
    "education": 0.10,
    "language_cert": 0.10
  }
}
```

**Enum values:**

| Field | Allowed values |
|-------|----------------|
| `workplace.employment_type` | `FULL_TIME` · `PART_TIME` · `INTERNSHIP` · `CONTRACT` · `FREELANCE` |
| `workplace.work_mode` | `ONSITE` · `HYBRID` · `REMOTE` |
| `skills_config.must_have_skills[].min_proficiency` | `basic` · `working` · `strong` |
| `education.required_degree` | `none` · `college` · `bachelor` · `master` · `phd` |
| `languages[].requirement_type` | `required` · `preferred_communication` · `preferred_reading` · `none` |

### 2.2 AutoFillJdRequest

```json
{
  "description": "Mô tả JD thô từ Hiring Manager, tối thiểu 10 ký tự..."
}
```

### 2.3 HrRecruitmentInfoRequest

HR bổ sung sau khi JD ở trạng thái `PENDING_COMPLETION`. Ít nhất một trường phải được gửi.

```json
{
  "benefits": "Thưởng tháng 13, bảo hiểm sức khỏe, làm việc hybrid...",
  "contact_email": "hr@company.com",
  "contact_phone": "0901234567",
  "application_instructions": "Gửi CV trực tiếp qua hệ thống hoặc email kèm portfolio."
}
```

### 2.4 UpdateStatusRequest

HR chuyển trạng thái JD. `reason` bắt buộc khi status là `REJECTED` hoặc `REQUESTED_CHANGES`.

```json
{
  "status": "APPROVED",
  "reason": null
}
```

**Trạng thái HR được phép chuyển:** `COMPLETED` · `APPROVED` · `REJECTED` · `REQUESTED_CHANGES`

**Toàn bộ vòng đời JD:** `DRAFT` → `PENDING_COMPLETION` → `COMPLETED` → `APPROVED` / `REJECTED` / `REQUESTED_CHANGES`

**ParseStatus:** `PENDING` · `PARSED` · `VERIFIED_BY_HR` · `FAILED`

### 2.5 JdResponse

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "role": "Backend Developer",
  "level": "Middle",
  "workplace": {
    "employment_type": "FULL_TIME",
    "work_mode": "HYBRID",
    "work_location": "Cầu Giấy, Hà Nội"
  },
  "experience_range": {
    "min_experience_months": 24,
    "max_experience_months": 48
  },
  "skills_config": {
    "must_have_skills": [
      {
        "name": "C#",
        "canonical": "csharp",
        "min_proficiency": "working"
      }
    ],
    "nice_to_have_skills": [
      {
        "name": "Redis",
        "canonical": "redis"
      }
    ],
    "skills": ["C#", "Redis"]
  },
  "domains": ["Fintech"],
  "technical_focus": ["api_design"],
  "description": "Phát triển và tối ưu hệ thống RESTful API cốt lõi...",
  "required_experience": "Tối thiểu 2 năm kinh nghiệm...",
  "benefits": "Thưởng tháng 13...",
  "education": {
    "required_degree": "bachelor",
    "preferred_majors": ["Software Engineering"],
    "is_strict": false
  },
  "languages": [
    {
      "language": "English",
      "requirement_type": "preferred_reading",
      "min_level": "technical_reading"
    }
  ],
  "certifications": {
    "required": [],
    "preferred": ["AWS Certified Developer"]
  },
  "scoring_weights": {
    "tech_skills": 0.30,
    "experience_depth": 0.35,
    "domain_semantic": 0.15,
    "education": 0.10,
    "language_cert": 0.10
  },
  "contact_info": {
    "contact_email": "hr@company.com",
    "contact_phone": "0901234567",
    "application_instructions": "Gửi CV trực tiếp qua hệ thống hoặc email kèm portfolio."
  },
  "status": "APPROVED",
  "parse_status": "VERIFIED_BY_HR",
  "reason": null,
  "created_by": "11111111-2222-3333-4444-555555555555",
  "created_at": "2026-11-29T07:30:00Z",
  "updated_at": "2026-11-29T07:35:00Z"
}
```

> **Ghi chú:** `skills_config.skills` là flat list tổng hợp từ `must_have_skills` và `nice_to_have_skills`, dùng để tương thích ngược với các component cũ.

---

## 3. Cấu trúc chuẩn hóa CV (`cv_structured`)

### 3.1 Tổng quan hai lớp xử lý

CV đi qua hai lớp schema trước khi vào scoring pipeline:

| Lớp | Schema | Mô tả |
|-----|--------|-------|
| **Trích xuất** | `GeminiCVSchema` | JSON Schema truyền vào LLM (Gemini) — LLM điền theo đúng cấu trúc này |
| **Chuẩn hóa** | `cv_structured` | JSON do backend Python tạo ra sau khi tính toán và làm giàu dữ liệu — đầu vào thực sự của scoring pipeline |

Quy tắc: **LLM chỉ trích xuất, Python tính toán.**

```
GeminiCVSchema (LLM output)
    │
    ▼  Python backend: tính ngày tháng, chuẩn hóa canonical,
    │  phân loại proven_skills, phát hiện red_flags
    ▼
cv_structured  →  lưu JSONB (cvs + bảng con)
                    ├── embedding vector  →  jd_cv_similarity / search
                    └── enriched fields (proven_skills, red_flags, depth_evaluation, …)
                              →  scoring pipeline (`src/modules/scoring/`)
```

---

### 3.2 GeminiCVSchema — Schema trích xuất (LLM)

LLM nhận văn bản CV thô và phải trả về JSON khớp đúng schema này. Toàn bộ trường ngày là `YYYY-MM-DD`; backend Python mới tính số tháng.

```json
{
  "title": "Backend Developer",
  "summary": "Mô tả tổng quan về ứng viên...",
  "total_months_of_experience": 36,
  "expected_salary": "1500.00",
  "currency": "USD",
  "available_from": "2026-03-01",
  "candidate": {
    "full_name": "Nguyễn Văn A",
    "email": "nguyenvana@email.com",
    "phone_number": "0901234567",
    "address": "Hà Nội",
    "date_of_birth": "1998-05-15",
    "gender": "male",
    "linked_in_url": "https://linkedin.com/in/nguyenvana",
    "github_url": "https://github.com/nguyenvana",
    "portfolio_url": null
  },
  "skills": [
    {
      "skill": { "name": "C#", "skill_type": 1 },
      "months_of_experience": 24
    },
    {
      "skill": { "name": "Communication", "skill_type": 2 },
      "months_of_experience": null
    }
  ],
  "languages": [
    {
      "language": { "name": "English", "code": "en" },
      "proficiency": "intermediate",
      "certificate": "TOEIC 750"
    }
  ],
  "projects": [
    {
      "name": "Smart Recruitment System",
      "role": "Backend Developer",
      "start_date": "2025-01-01",
      "end_date": "2025-06-30",
      "team_size": 5,
      "responsibilities": "Thiết kế API, tối ưu database...",
      "achievements": "Giảm 40% thời gian xử lý CV...",
      "project_url": null,
      "github_url": "https://github.com/nguyenvana/smart-recruit",
      "description": null,
      "skills_used": ["C#", "FastAPI", "PostgreSQL"]
    }
  ],
  "educations": [
    {
      "institution": "Đại học Bách Khoa Hà Nội",
      "degree": "Bachelor",
      "field_of_study": "Software Engineering",
      "start_date": "2016-09-01",
      "end_date": "2020-06-30",
      "gpa": "3.5",
      "description": null
    }
  ],
  "work_experiences": [
    {
      "company_name": "FPT Software",
      "position": "Backend Developer",
      "employment_type": "FULL_TIME",
      "location": "Hà Nội",
      "start_date": "2020-07-01",
      "end_date": null,
      "is_current": true,
      "description": "Phát triển backend cho hệ thống Fintech...",
      "responsibilities": "Thiết kế RESTful API, tối ưu query PostgreSQL...",
      "achievements": "Cải thiện hiệu năng API 60%...",
      "skills_used": [".NET Core", "PostgreSQL", "Redis"]
    }
  ],
  "certificates": [
    {
      "name": "AWS Certified Developer – Associate",
      "issuing_organization": "Amazon Web Services",
      "issue_date": "2024-03-01",
      "expiration_date": "2027-03-01",
      "credential_id": "ABC123XYZ",
      "credential_url": "https://aws.amazon.com/verification/ABC123XYZ",
      "description": null
    }
  ]
}
```

**Enum values:**

| Field | Allowed values |
|-------|----------------|
| `candidate.gender` | `male` · `female` · `other` |
| `skills[].skill.skill_type` | `1` (Technical) · `2` (Soft) |
| `work_experiences[].employment_type` | `FULL_TIME` · `PART_TIME` · `CONTRACT` · `INTERNSHIP` · `FREELANCE` |
| `languages[].proficiency` | `beginner` · `elementary` · `intermediate` · `advanced` · `fluent` · `native` |

**Ràng buộc:**
- `start_date` không được sau `end_date` trong tất cả section có ngày.
- `work_experiences[].is_current = true` không được đi kèm `end_date`.
- `certificates[].expiration_date` không được trước `issue_date`.
- Trùng tên skill hoặc ngôn ngữ (case-insensitive) → chỉ giữ bản ghi đầu tiên.

**`skills_used` (work/project):** tên kỹ năng raw (nguyên văn trong CV) có bằng chứng
sử dụng trong mục đó — LLM nhận diện theo ngữ cảnh. Backend Python chuẩn hóa các tên
này về `canonical` qua synonym dictionary (`skill_synonyms.json`) rồi mới ghi vào
`skills_canonical`; substring matching chỉ còn vai trò fallback khi LLM bỏ sót.
LLM **không** tự sinh `canonical` — nó không biết từ điển synonym của hệ thống.

---

### 3.3 `cv_structured` — Schema chuẩn hóa (Scoring Pipeline)

Backend Python nhận `GeminiCVSchema`, tính toán và làm giàu thêm để tạo ra `cv_structured` — JSON lưu vào DB (snapshot + cột enriched trên `cvs`). **Pipeline chấm điểm** (`CvScoringOrchestrator`) load từ các bảng quan hệ đã persist (`proven_skills`, `experience_stats`, `red_flags`, `work_experiences.depth_evaluation`, …) và JD của phiên — xem [rule scoring.md](./rule%20scoring.md) Phụ lục A.

```json
{
  "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
  "recruitment_session_id": "11111111-2222-3333-4444-555555555555",
  "title": "Backend Developer",
  "summary": "Mô tả tổng quan về ứng viên...",
  "note": null,
  "interview_schedule": null,
  "total_months_of_experience": 54,
  "expected_salary": "1500.00",
  "currency": "USD",
  "available_from": "2026-03-01T00:00:00Z",
  "processing_status": "completed",
  "status": "active",
  "created_at": "2026-11-29T07:00:00Z",
  "updated_at": "2026-11-29T07:35:00Z",

  "candidate": {
    "id": "cccccccc-dddd-eeee-ffff-000000000000",
    "full_name": "Nguyễn Văn A",
    "email": "nguyenvana@email.com",
    "phone_number": "0901234567",
    "address": "Hà Nội",
    "date_of_birth": "1998-05-15T00:00:00Z",
    "gender": "male",
    "linked_in_url": "https://linkedin.com/in/nguyenvana",
    "github_url": "https://github.com/nguyenvana",
    "portfolio_url": null,
    "created_at": "2026-11-28T10:00:00Z",
    "updated_at": "2026-11-28T10:00:00Z"
  },

  "cv_level": {
    "id": "llllllll-mmmm-nnnn-oooo-pppppppppppp",
    "name": "Middle",
    "description": "2–5 năm kinh nghiệm thực chiến",
    "order": 3,
    "created_at": "2026-01-01T00:00:00Z",
    "updated_at": "2026-01-01T00:00:00Z"
  },

  "experience_stats": {
    "total_formal_exp_months": 54,
    "total_internship_months": 6,
    "avg_tenure_months": 27.0,
    "domains": ["Fintech", "HRTech"],
    "technical_focus": ["api_design", "database_optimization"]
  },

  "files": [
    {
      "id": "ffffffff-gggg-hhhh-iiii-jjjjjjjjjjjj",
      "cv_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
      "file_name": "NguyenVanA_CV.pdf",
      "file_path": "cv/2026/11/NguyenVanA_CV.pdf",
      "file_type": "pdf",
      "file_size": 204800,
      "processing_status": "completed",
      "is_primary": true,
      "needs_review": false,
      "extraction_stage": null,
      "created_at": "2026-11-29T07:00:00Z",
      "updated_at": "2026-11-29T07:05:00Z"
    }
  ],

  "work_experiences": [
    {
      "id": "wwwwwwww-xxxx-yyyy-zzzz-000000000001",
      "company_name": "FPT Software",
      "position": "Backend Developer",
      "employment_type": "FULL_TIME",
      "location": "Hà Nội",
      "start_date": "2020-07-01T00:00:00Z",
      "end_date": null,
      "is_current": true,
      "duration_months": 77,
      "description": "Phát triển backend cho hệ thống Fintech...",
      "responsibilities": "Thiết kế RESTful API, tối ưu query PostgreSQL...",
      "achievements": "Cải thiện hiệu năng API 60%...",
      "skills_canonical": ["csharp", "postgresql", "dotnet"],
      "domains": ["Fintech"],
      "technical_focus": ["api_design", "database_optimization"],
      "depth_evaluation": {
        "technical_complexity_score": 4,
        "impact_score": 4,
        "ownership_level": "Feature Owner",
        "evidence_quote": "Cải thiện hiệu năng API 60%..."
      },
      "created_at": "2026-11-29T07:10:00Z",
      "updated_at": "2026-11-29T07:10:00Z"
    }
  ],

  "educations": [
    {
      "id": "eeeeeeee-ffff-gggg-hhhh-000000000002",
      "institution": "Đại học Bách Khoa Hà Nội",
      "degree": "bachelor",
      "field_of_study": "Software Engineering",
      "is_tech_major": true,
      "start_date": "2016-09-01T00:00:00Z",
      "end_date": "2020-06-30T00:00:00Z",
      "gpa": "3.5",
      "gpa_scale": 4.0,
      "description": null,
      "created_at": "2026-11-29T07:10:00Z",
      "updated_at": "2026-11-29T07:10:00Z"
    }
  ],

  "projects": [
    {
      "id": "pppppppp-qqqq-rrrr-ssss-000000000003",
      "name": "Smart Recruitment System",
      "description": "Hệ thống tuyển dụng thông minh...",
      "role": "Backend Developer",
      "start_date": "2025-01-01T00:00:00Z",
      "end_date": "2025-06-30T00:00:00Z",
      "duration_months": 6,
      "has_public_repo": true,
      "team_size": 5,
      "responsibilities": "Thiết kế API, tối ưu database...",
      "achievements": "Giảm 40% thời gian xử lý CV...",
      "project_url": null,
      "github_url": "https://github.com/nguyenvana/smart-recruit",
      "skills_canonical": ["csharp", "postgresql", "fastapi"],
      "domains": ["HRTech"],
      "technical_focus": ["api_design", "database_optimization"],
      "depth_evaluation": {
        "technical_complexity_score": 4,
        "impact_score": 3,
        "ownership_level": "Core Contributor",
        "evidence_quote": "Giảm 40% thời gian xử lý CV..."
      },
      "created_at": "2026-11-29T07:10:00Z",
      "updated_at": "2026-11-29T07:10:00Z"
    }
  ],

  "certificates": [
    {
      "id": "cccccccc-dddd-eeee-ffff-000000000004",
      "name": "AWS Certified Developer – Associate",
      "issuing_organization": "Amazon Web Services",
      "issue_date": "2024-03-01T00:00:00Z",
      "expiration_date": "2027-03-01T00:00:00Z",
      "credential_id": "ABC123XYZ",
      "credential_url": "https://aws.amazon.com/verification/ABC123XYZ",
      "credibility_tier": "industry_recognized",
      "description": null,
      "created_at": "2026-11-29T07:10:00Z",
      "updated_at": "2026-11-29T07:10:00Z"
    }
  ],

  "listed_skills": [
    {
      "cv_skill_id": "ssssssss-tttt-uuuu-vvvv-000000000005",
      "skill_id": "kkkkkkkk-llll-mmmm-nnnn-000000000006",
      "skill_type": "TECHNICAL",
      "name": "C#",
      "canonical": "csharp",
      "description": null,
      "months_of_experience": 24
    },
    {
      "cv_skill_id": "ssssssss-tttt-uuuu-vvvv-000000000007",
      "skill_id": "kkkkkkkk-llll-mmmm-nnnn-000000000008",
      "skill_type": "TECHNICAL",
      "name": "PostgreSQL",
      "canonical": "postgresql",
      "description": null,
      "months_of_experience": 18
    },
    {
      "cv_skill_id": "ssssssss-tttt-uuuu-vvvv-000000000009",
      "skill_id": "kkkkkkkk-llll-mmmm-nnnn-000000000010",
      "skill_type": "SOFT",
      "name": "Communication",
      "canonical": "communication",
      "description": null,
      "months_of_experience": null
    }
  ],

  "proven_skills": [
    {
      "canonical": "csharp",
      "total_months_used": 35,
      "work_exp_count": 1,
      "project_count": 1
    },
    {
      "canonical": "postgresql",
      "total_months_used": 35,
      "work_exp_count": 1,
      "project_count": 1
    }
  ],

  "languages": [
    {
      "cv_language_id": "llllllll-mmmm-nnnn-oooo-000000000011",
      "language_id": "aaaaaaaa-bbbb-cccc-dddd-000000000012",
      "name": "English",
      "code": "en",
      "proficiency": "intermediate",
      "certificate": "TOEIC 750"
    }
  ],

  "red_flags": {
    "job_hopping_detected": false,
    "employment_gaps_months": 0,
    "keyword_stuffing_ratio": 0.0
  }
}
```