# Lược đồ chuẩn hóa dữ liệu cho JD và CV

## 1. Nguyên tắc thiết kế Schema

- Cả **JD** và **CV** đều phải được chuẩn hóa về cấu trúc JSON có kiểu dữ liệu rõ ràng (lưu trữ linh hoạt bằng `JSONB` trong PostgreSQL) trước khi chạy logic chấm điểm.
- **Không giao phép tính cộng trừ ngày tháng cho LLM:** LLM chỉ trích xuất chuỗi ngày (`YYYY-MM` hoặc trạng thái hiện tại); backend Python tính toán số tháng kinh nghiệm, thời gian gắn bó trung bình và khoảng trống thời gian.
- **Tách bạch kỹ năng tự khai và kỹ năng có bằng chứng:** Phân biệt `listed_skills` (danh sách kỹ năng liệt kê) với `proven_skills` (kỹ năng xuất hiện và có ngữ cảnh sử dụng trong kinh nghiệm/dự án).
- **Chuẩn hóa tên kỹ năng (`canonical`):** Ánh xạ các biến thể tên gọi (ví dụ: `Postgres` / `PostgreSQL`, `C#` / `.NET` / `ASP.NET Core`, `ReactJS` / `React`) về định danh chuẩn thống nhất giữa JD, CV và từ điển kỹ năng.

---

## 2. Cấu trúc chuẩn hóa JD (`jd_structured`)
Create / Update / AI Auto-Fill DTO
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
    ],
  },
  "domains": [
    "Fintech",
    "SaaS"
  ],
  "technical_focus": [
    "database_optimization",
    "api_design",
    "background_jobs"
  ],
  "description": "Phát triển và tối ưu hệ thống RESTful API cốt lõi...",
  "benefits": "Thưởng tháng 13, bảo hiểm sức khỏe, làm việc hybrid...",
  "education": {
    "required_degree": "bachelor",
    "preferred_majors": [
      "Software Engineering",
      "Computer Science"
    ],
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
    "preferred": [
      "AWS Certified Developer"
    ]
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
  "status": "DRAFT"
}
---

Response DTO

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
    "skills": [
      "C#",
      "Redis"
    ]
  },
  "domains": [
    "Fintech"
  ],
  "technical_focus": [
    "api_design"
  ],
  "description": "Phát triển và tối ưu hệ thống RESTful API cốt lõi...",
  "required_experience": "Tối thiểu 2 năm kinh nghiệm...",
  "benefits": "Thưởng tháng 13...",
  "education": {
    "required_degree": "bachelor",
    "preferred_majors": [
      "Software Engineering"
    ],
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
    "preferred": []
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
    "application_instructions": "Gửi CV trực tiếp qua hệ thống..."
  },
  "status": "APPROVED",
  "parse_status": "VERIFIED_BY_HR",
  "reason": null,
  "created_by": "11111111-2222-3333-4444-555555555555",
  "created_at": "2026-11-29T07:30:00Z",
  "updated_at": "2026-11-29T07:35:00Z"
}
---

## 3. Cấu trúc chuẩn hóa CV (`cv_structured`)

```json
{
  "candidate_meta": {
    "full_name": "string",
    "email": "string | null",
    "phone": "string | null",
    "location": "string | null",
    "links": {
      "github": "string | null",
      "linkedin": "string | null",
      "portfolio": "string | null"
    },
    "inferred_level": "Intern | Fresher | Junior | Middle | Senior | Lead",
    "total_formal_exp_months": 0,
    "total_internship_months": 0,
    "avg_tenure_months": 0.0
  },
  "skills_inventory": {
    "listed_skills": [
      { "name": "string", "canonical": "string" }
    ],
    "proven_skills": [
      {
        "canonical": "string",
        "total_months_used": 0,
        "project_count": 0
      }
    ]
  },
  "work_experience": [
    {
      "company_name": "string",
      "company_context": "string",
      "role_title": "string",
      "employment_type": "fulltime | parttime | internship | freelance | contract",
      "start_date": "YYYY-MM | null",
      "end_date": "YYYY-MM | Present | null",
      "is_current": false,
      "duration_months": 0,
      "skills_used": ["string"],
      "domains": ["string"],
      "responsibilities_and_achievements": ["string"],
      "quantifiable_metrics": ["string"],
      "depth_evaluation": {
        "technical_complexity_score": 1,
        "impact_score": 1,
        "ownership_level": "string",
        "evidence_quote": "string"
      }
    }
  ],
  "personal_and_academic_projects": [
    {
      "project_name": "string",
      "role": "string",
      "duration_months": 0,
      "skills_used": ["string"],
      "description": "string",
      "has_live_demo_or_repo": false
    }
  ],
  "education": [
    {
      "institution": "string",
      "degree": "college | bachelor | master | phd | other",
      "major": "string",
      "is_tech_major": true,
      "graduation_year": 2025,
      "gpa": null,
      "gpa_scale": null,
      "honors_or_awards": ["string"]
    }
  ],
  "languages": [
    {
      "language": "string",
      "proficiency_level": "string",
      "certificate_name": "string | null",
      "score": "string | null"
    }
  ],
  "certifications": [
    {
      "name": "string",
      "issuer": "string | null",
      "year": null,
      "credibility_tier": "industry_recognized | course_completion | other"
    }
  ],
  "red_flags": {
    "job_hopping_detected": false,
    "employment_gaps_months": 0,
    "keyword_stuffing_ratio": 0.0
  }
}
```
