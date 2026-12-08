# CV Detail — Cấu trúc JSON (`CvDetailDTO`)

Tài liệu mô tả **schema JSON** của hồ sơ CV đầy đủ (CV v2). Đây là contract chung cho:

- `GET /api/v1/cvs/{id}` — response `data`
- `POST /api/v1/cvs/filter?expand=full` — mỗi phần tử trong `data[]`
- `PATCH /api/v1/cvs/{id}` — response sau cập nhật một phần
- `UpsertCvDetailHandler` — snapshot nội bộ sau extraction / chỉnh sửa

**Nguồn code:** `src/modules/cv/presentation/dtos/cv_detail.py` và các DTO lồng nhau trong `src/modules/cv/presentation/dtos/`.

---

## 1. Envelope API

Các endpoint HTTP bọc payload trong `DataResponse`:

```json
{
  "success": true,
  "data": { }
}
```

Phần `{ }` bên dưới là **đúng một object `CvDetailDTO`**.

---

## 2. Ví dụ JSON đầy đủ

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "created_at": "2025-06-01T10:00:00+00:00",
  "updated_at": "2025-06-15T08:30:00+00:00",

  "recruitment_session_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "title": "Senior Backend Engineer",
  "summary": "8+ years building distributed systems and APIs.",
  "note": "Ưu tiên phỏng vấn tuần sau.",
  "interview_schedule": "2025-06-20T14:00:00+00:00",
  "total_months_of_experience": 96,
  "processing_status": "completed",
  "status": "ACTIVE",
  "level": "Senior",

  "candidate": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "created_at": "2025-05-20T09:00:00+00:00",
    "updated_at": "2025-06-15T08:30:00+00:00",
    "full_name": "Nguyen Van A",
    "email": "nguyenvana@example.com",
    "phone_number": "0901234567",
    "address": "Ho Chi Minh City, Vietnam",
    "date_of_birth": "1992-03-15T00:00:00+00:00",
    "gender": "male",
    "linked_in_url": "https://linkedin.com/in/nguyenvana",
    "github_url": "https://github.com/nguyenvana",
    "portfolio_url": null
  },

  "cv_level": {
    "id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
    "created_at": "2025-01-01T00:00:00+00:00",
    "updated_at": "2025-01-01T00:00:00+00:00",
    "name": "Senior",
    "description": "5+ years relevant experience",
    "order": 4
  },

  "files": [
    {
      "id": "c3d4e5f6-a7b8-9012-cdef-123456789012",
      "created_at": "2025-06-01T10:00:00+00:00",
      "updated_at": "2025-06-10T12:00:00+00:00",
      "cv_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "file_name": "cv_nguyen_van_a.pdf",
      "file_path": "uploads/cvs/2025/06/cv_nguyen_van_a.pdf",
      "file_type": "pdf",
      "file_size": 524288,
      "processing_status": "completed",
      "is_primary": true,
      "needs_review": false,
      "extraction_stage": "persisted"
    }
  ],

  "work_experiences": [
    {
      "id": "d4e5f6a7-b8c9-0123-def0-234567890123",
      "created_at": "2025-06-10T11:00:00+00:00",
      "updated_at": "2025-06-10T12:00:00+00:00",
      "company_name": "Tech Corp",
      "position": "Senior Backend Engineer",
      "employment_type": "FULL_TIME",
      "location": "Ho Chi Minh City",
      "start_date": "2021-01-01T00:00:00+00:00",
      "end_date": null,
      "is_current": true,
      "description": "Microservices platform for e-commerce.",
      "responsibilities": "Own payment and order services.",
      "achievements": "Reduced p99 latency by 40%.",
      "duration_months": 54,
      "skills_canonical": ["python", "postgresql", "redis", "kafka"],
      "domains": ["e-commerce", "fintech"],
      "technical_focus": ["distributed-systems", "api-design"],
      "depth_evaluation": {
        "technical_complexity_score": 4,
        "impact_score": 4,
        "ownership_level": "Feature Owner",
        "evidence_quote": "Led redesign of payment service handling 2M req/day"
      }
    }
  ],

  "educations": [
    {
      "id": "e5f6a7b8-c9d0-1234-ef01-345678901234",
      "created_at": "2025-06-10T11:00:00+00:00",
      "updated_at": "2025-06-10T12:00:00+00:00",
      "institution": "HCMUT",
      "degree": "Bachelor",
      "field_of_study": "Computer Science",
      "start_date": "2010-09-01T00:00:00+00:00",
      "end_date": "2014-06-30T00:00:00+00:00",
      "gpa": "3.65",
      "description": null,
      "is_tech_major": true,
      "gpa_scale": 4.0
    }
  ],

  "projects": [
    {
      "id": "f6a7b8c9-d0e1-2345-f012-456789012345",
      "created_at": "2025-06-10T11:00:00+00:00",
      "updated_at": "2025-06-10T12:00:00+00:00",
      "name": "Open Source Task Queue",
      "description": "Lightweight distributed task queue in Python.",
      "role": "Maintainer",
      "start_date": "2019-03-01T00:00:00+00:00",
      "end_date": null,
      "team_size": 3,
      "responsibilities": "Architecture and core library.",
      "achievements": "2k+ GitHub stars.",
      "project_url": "https://example.com/taskqueue",
      "github_url": "https://github.com/nguyenvana/taskqueue",
      "duration_months": 72,
      "has_public_repo": true,
      "skills_canonical": ["python", "redis"],
      "domains": ["developer-tools"],
      "technical_focus": ["concurrency"],
      "depth_evaluation": {
        "technical_complexity_score": 3,
        "impact_score": 3,
        "ownership_level": "Lead",
        "evidence_quote": "Designed worker pool and retry semantics"
      }
    }
  ],

  "certificates": [
    {
      "id": "a7b8c9d0-e1f2-3456-0123-567890123456",
      "created_at": "2025-06-10T11:00:00+00:00",
      "updated_at": "2025-06-10T12:00:00+00:00",
      "name": "AWS Solutions Architect Associate",
      "issuing_organization": "Amazon Web Services",
      "issue_date": "2023-05-01T00:00:00+00:00",
      "expiration_date": "2026-05-01T00:00:00+00:00",
      "credential_id": "ABC123",
      "credential_url": "https://aws.amazon.com/verification",
      "description": null,
      "credibility_tier": "industry_recognized"
    }
  ],

  "skills": [
    {
      "cv_skill_id": "b8c9d0e1-f2a3-4567-1234-678901234567",
      "skill_id": "c9d0e1f2-a3b4-5678-2345-789012345678",
      "skill_type": "BACKEND",
      "name": "Python",
      "description": null,
      "months_of_experience": 60,
      "canonical": "python"
    }
  ],

  "languages": [
    {
      "cv_language_id": "d0e1f2a3-b4c5-6789-3456-890123456789",
      "language_id": "e1f2a3b4-c5d6-7890-4567-901234567890",
      "name": "English",
      "code": "en",
      "proficiency": "advanced",
      "certificate": "IELTS 7.5"
    }
  ],

  "jd_match": {
    "jd_id": "f2a3b4c5-d6e7-8901-5678-012345678901",
    "recruitment_session_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "aggregate": "mean",
    "pair_count": 3,
    "score": 0.82,
    "pairs": [
      {
        "pair": "description_profile",
        "similarity": 0.85,
        "included_in_aggregate": true,
        "jd_content": "Vị trí: Backend Developer | Cấp bậc: Middle\nMô tả: ...",
        "cv_content": "Vị trí: Senior Backend | KN: 96 tháng\nTóm tắt: ...",
        "cv_chunk_index": 0,
        "cv_source_id": null
      },
      {
        "pair": "skills_skills",
        "similarity": 0.78,
        "included_in_aggregate": true,
        "jd_content": "Kỹ năng yêu cầu: python, postgresql",
        "cv_content": "Kỹ năng: python (60 tháng, proven), postgresql",
        "cv_chunk_index": 0,
        "cv_source_id": null
      },
      {
        "pair": "requirements_experience",
        "similarity": 0.84,
        "included_in_aggregate": true,
        "jd_content": "Kinh nghiệm: ...\nThời lượng: Tối thiểu 24 tháng",
        "cv_content": "Vị trí: Backend Engineer | Công ty: Tech Corp\nMô tả: ...",
        "cv_chunk_index": 1,
        "cv_source_id": "880e8400-e29b-41d4-a716-446655440010"
      },
      {
        "pair": "requirements_project",
        "similarity": null,
        "included_in_aggregate": false,
        "jd_content": "Kinh nghiệm: ...\nThời lượng: Tối thiểu 24 tháng",
        "cv_content": null,
        "cv_chunk_index": null,
        "cv_source_id": null
      }
    ]
  },

  "experience_stats": {
    "total_formal_exp_months": 90,
    "total_internship_months": 6,
    "avg_tenure_months": 30.0,
    "domains": ["e-commerce", "fintech"],
    "technical_focus": ["distributed-systems", "api-design"]
  },

  "proven_skills": [
    {
      "canonical": "python",
      "total_months_used": 60,
      "work_exp_count": 2,
      "project_count": 1
    }
  ],

  "red_flags": {
    "job_hopping_detected": false,
    "employment_gaps_months": 0,
    "keyword_stuffing_ratio": 0.05
  },

  "final_score": 72.45,
  "score": {
    "cv_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "jd_id": "f2a3b4c5-d6e7-8901-5678-012345678901",
    "final_score": 72.45,
    "weighted_sum": 79.3,
    "disqualified": false,
    "disqualification_reasons": [],
    "has_unevaluated_items": false,
    "unevaluated_item_titles": [],
    "component_scores": {
      "tech_skills": 85.2,
      "experience_depth": 68.0,
      "domain_semantic": 75.0,
      "education": 78.0,
      "language_cert": 75.0
    },
    "weights_used": {
      "tech_skills": 0.35,
      "experience_depth": 0.3,
      "domain_semantic": 0.2,
      "education": 0.1,
      "language_cert": 0.05
    },
    "penalty": {
      "missing_must_have_skills": [],
      "missing_must_have_penalty": 0.0,
      "exp_range_shortage_months": 0,
      "exp_range_penalty": 0.0,
      "hard_constraint_violations": [],
      "hard_constraint_penalty": 0.0,
      "job_hopping_penalty": 0.0,
      "employment_gap_penalty": 0.0,
      "keyword_stuffing_penalty": 0.0
    },
    "reasons": {
      "tech": "5/5 must-have proven.",
      "exp": "avg top-3: 76.2, avg all: 68.4.",
      "domain": "2/2 domains khớp.",
      "edu": "bachelor đúng yêu cầu.",
      "lang_cert": "JD không yêu cầu.",
      "penalty": "Không có điểm phạt."
    }
  }
}
```

---

## 3. Trường gốc — `CvDetailDTO`

Mọi entity con kế thừa `EntityResponseDTO` đều có `id`, `created_at`, `updated_at` (ISO 8601, UTC).  
`SkillDetailDTO` / `LanguageDetailDTO` / `JdCvMatchDTO` **không** có `created_at` / `updated_at`.

| Trường | Kiểu JSON | Bắt buộc | Mô tả |
|--------|-----------|----------|--------|
| `id` | `string` (UUID) | Có | ID hồ sơ CV |
| `created_at` | `string` (datetime) | Có | Thời điểm tạo |
| `updated_at` | `string` (datetime) | Có | Cập nhật lần cuối |
| `recruitment_session_id` | `string` (UUID) | Có | Phiên tuyển dụng |
| `title` | `string` | Có | Tiêu đề / vị trí ứng tuyển |
| `summary` | `string \| null` | Có | Tóm tắt CV |
| `note` | `string \| null` | Không | Ghi chú nội bộ HR |
| `interview_schedule` | `string \| null` | Không | Lịch phỏng vấn (chuỗi lưu DB) |
| `total_months_of_experience` | `integer \| null` | Có | Tổng tháng KN (extract / HR) |
| `processing_status` | `string` | Có | Trạng thái pipeline file — xem §7 |
| `status` | `string` | Có | Trạng thái nghiệp vụ CV — xem §7 |
| `level` | `string \| null` | Không | Seniority do LLM gợi ý: `Intern`, `Junior`, `Middle`, `Senior`, `Lead`, `Principal` |
| `candidate` | `object` | Có | Ứng viên — §4.1 |
| `cv_level` | `object \| null` | Có | Level master data (HR gán) — §4.2 |
| `files` | `array` | Có | File đính kèm — §4.3 |
| `work_experiences` | `array` | Có | Kinh nghiệm — §4.4 |
| `educations` | `array` | Có | Học vấn — §4.5 |
| `projects` | `array` | Có | Dự án — §4.6 |
| `certificates` | `array` | Có | Chứng chỉ — §4.7 |
| `skills` | `array` | Có | Kỹ năng (flatten join) — §4.8 |
| `languages` | `array` | Có | Ngôn ngữ (flatten join) — §4.9 |
| `jd_match` | `object \| null` | Không | Điểm embedding JD↔CV khi list/filter có JD — §4.10 |
| `experience_stats` | `object \| null` | Không | Tổng hợp v2 (Python) — §4.11 |
| `proven_skills` | `array` | Không | Kỹ năng có bằng chứng — §4.12 |
| `red_flags` | `object \| null` | Không | Cờ rủi ro — §4.13 |
| `final_score` | `number \| null` | Không | Điểm tổng 0–100; `null` nếu chưa chấm |
| `score` | `object \| null` | Không | Breakdown `ScoringResult` — §5 |

---

## 4. Object lồng nhau

### 4.1 `candidate` — `CandidateDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `full_name` | `string` | Họ tên |
| `email` | `string \| null` | Email |
| `phone_number` | `string \| null` | SĐT |
| `address` | `string \| null` | Địa chỉ |
| `date_of_birth` | `string (datetime) \| null` | Ngày sinh |
| `gender` | `string \| null` | `male` \| `female` \| `other` |
| `linked_in_url` | `string \| null` | LinkedIn |
| `github_url` | `string \| null` | GitHub |
| `portfolio_url` | `string \| null` | Portfolio |

### 4.2 `cv_level` — `CvLevelDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `name` | `string` | Tên level (catalog) |
| `description` | `string \| null` | Mô tả |
| `order` | `integer` | Thứ tự sort |

`level` (trên CV) khác `cv_level`: `level` là nhãn LLM; `cv_level` là bản ghi master HR chọn.

### 4.3 `files[]` — `CvFileDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `cv_id` | `string` (UUID) | FK CV |
| `file_name` | `string` | Tên file gốc |
| `file_path` | `string` | Đường dẫn lưu trữ |
| `file_type` | `string` | `pdf`, `docx`, `png`, … — §7 |
| `file_size` | `integer` | Bytes |
| `processing_status` | `string` | Giống enum processing CV |
| `is_primary` | `boolean` | File chính |
| `needs_review` | `boolean` | Cần HR review (từ extraction report) |
| `extraction_stage` | `string \| null` | Giai đoạn pipeline gần nhất |

### 4.4 `work_experiences[]` — `WorkExperienceDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `company_name` | `string \| null` | Công ty |
| `position` | `string \| null` | Chức danh |
| `employment_type` | `string \| null` | `FULL_TIME`, `PART_TIME`, … — §7 |
| `location` | `string \| null` | Địa điểm |
| `start_date` | `datetime \| null` | Bắt đầu |
| `end_date` | `datetime \| null` | Kết thúc (`null` nếu đang làm) |
| `is_current` | `boolean` | Đang làm việc tại đây |
| `description` | `string \| null` | Mô tả |
| `responsibilities` | `string \| null` | Trách nhiệm |
| `achievements` | `string \| null` | Thành tựu |
| `duration_months` | `integer \| null` | **v2** — Python tính từ ngày |
| `skills_canonical` | `string[]` | **v2** — skill chuẩn hóa gắn mục này |
| `domains` | `string[]` | **v2** — domain nghề |
| `technical_focus` | `string[]` | **v2** — trọng tâm kỹ thuật |
| `depth_evaluation` | `object \| null` | **v2** — rubric LLM — §4.14 |

### 4.5 `educations[]` — `EducationDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `institution` | `string \| null` | Trường |
| `degree` | `string \| null` | Bằng cấp |
| `field_of_study` | `string \| null` | Chuyên ngành |
| `start_date` / `end_date` | `datetime \| null` | Thời gian học |
| `gpa` | `string \| null` | `Decimal` serialize dạng chuỗi (vd. `"3.65"`) |
| `description` | `string \| null` | Ghi chú |
| `is_tech_major` | `boolean` | **v2** — ngành kỹ thuật |
| `gpa_scale` | `number \| null` | **v2** — thang điểm (vd. `4.0`) |

### 4.6 `projects[]` — `ProjectDTO`

Giống work experience về các trường v2 (`duration_months`, `skills_canonical`, `domains`, `technical_focus`, `depth_evaluation`, `has_public_repo`).

| Trường bổ sung | Kiểu | Mô tả |
|----------------|------|--------|
| `name` | `string \| null` | Tên dự án |
| `role` | `string \| null` | Vai trò |
| `team_size` | `integer \| null` | Quy mô team |
| `project_url` | `string \| null` | URL dự án |
| `github_url` | `string \| null` | Repo |
| `has_public_repo` | `boolean` | **v2** — có repo công khai |

### 4.7 `certificates[]` — `CertificateDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `name` | `string \| null` | Tên chứng chỉ |
| `issuing_organization` | `string \| null` | Đơn vị cấp |
| `issue_date` / `expiration_date` | `datetime \| null` | Hiệu lực |
| `credential_id` / `credential_url` | `string \| null` | Mã / link xác minh |
| `description` | `string \| null` | Mô tả |
| `credibility_tier` | `string \| null` | **v2** — `industry_recognized` \| `course_completion` \| `other` |

### 4.8 `skills[]` — `SkillDetailDTO`

Flatten `cv_skills` + `skills` (không lồng object `skill` riêng).

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `cv_skill_id` | `string` (UUID) | ID bản ghi join |
| `skill_id` | `string` (UUID) | ID skill master |
| `skill_type` | `string` | Tên enum `SkillType`: `FRONTEND`, `BACKEND`, `DATABASE`, … |
| `name` | `string` | Tên hiển thị |
| `description` | `string \| null` | Mô tả skill |
| `months_of_experience` | `integer \| null` | Tháng KN khai báo trên CV |
| `canonical` | `string \| null` | **v2** — tên chuẩn hóa (matching / scoring) |

### 4.9 `languages[]` — `LanguageDetailDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `cv_language_id` | `string` (UUID) | ID join |
| `language_id` | `string` (UUID) | ID language master |
| `name` | `string` | Tên ngôn ngữ |
| `code` | `string \| null` | ISO (vd. `en`, `vi`) |
| `proficiency` | `string \| null` | `beginner` … `native` — §7 |
| `certificate` | `string \| null` | Chứng chỉ (IELTS, …) |

### 4.10 `jd_match` — `JdCvMatchDTO`

Chỉ có khi API list/filter tính similarity với JD của session.

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `jd_id` | `string` (UUID) | JD |
| `recruitment_session_id` | `string` (UUID) | Session |
| `aggregate` | `string` | `mean` \| `sum` |
| `pair_count` | `integer` | Số cặp vector có đủ hai phía (0–4) |
| `score` | `number \| null` | Cosine similarity tổng hợp |
| `pairs` | `JdCvMatchPairDTO[]` | Luôn length 4 khi có `jd_match`; mỗi phần tử: `pair`, `similarity`, `included_in_aggregate`, `jd_content`, `cv_content`, `cv_chunk_index?`, `cv_source_id?` |

**`pairs[].pair`:** `description_profile` \| `skills_skills` \| `requirements_experience` \| `requirements_project`.

### 4.11 `experience_stats` — `ExperienceStatsDTO`

Tính bởi `CvEnrichmentService`; không gửi qua partial update.

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `total_formal_exp_months` | `integer` | KN chính thức |
| `total_internship_months` | `integer` | Thực tập |
| `avg_tenure_months` | `number` | Thâm niên trung bình mỗi job |
| `domains` | `string[]` | Domain gộp toàn CV |
| `technical_focus` | `string[]` | Technical focus gộp |

### 4.12 `proven_skills[]` — `ProvenSkillDTO`

Kỹ năng có bằng chứng trong work/project (khác `skills[]` chỉ liệt kê).

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `canonical` | `string` | Skill chuẩn |
| `total_months_used` | `integer` | Tổng tháng sử dụng (cộng dồn) |
| `work_exp_count` | `integer` | Số mục work exp |
| `project_count` | `integer` | Số mục project |

### 4.13 `red_flags` — `RedFlagsDTO`

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `job_hopping_detected` | `boolean` | Nhảy việc nhanh |
| `employment_gaps_months` | `integer` | Tổng tháng gap |
| `keyword_stuffing_ratio` | `number` | 0.0–1.0 — tỷ lệ skill chỉ khai báo |

### 4.14 `depth_evaluation` (trong work / project)

Object tự do (`dict`), khớp value object domain:

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `technical_complexity_score` | `integer` | 1–5 |
| `impact_score` | `integer` | 1–5 |
| `ownership_level` | `string` | `Lead`, `Feature Owner`, `Core Contributor`, `Contributor`, `Executor` |
| `evidence_quote` | `string` | Trích dẫn từ CV |

---

## 5. `score` — breakdown chấm điểm

`score` là `ScoringResult` serialize JSONB (`cvs.score`). `final_score` ở root trùng giá trị tiện sort/list; chi tiết nằm trong `score`.

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `cv_id`, `jd_id` | `string` (UUID) | Cặp chấm |
| `final_score` | `number` | Điểm sau penalty |
| `weighted_sum` | `number` | Tổng có trọng số trước penalty |
| `disqualified` | `boolean` | Loại cứng |
| `disqualification_reasons` | `string[]` | Lý do loại |
| `has_unevaluated_items` | `boolean` | Còn work/project chưa depth eval |
| `unevaluated_item_titles` | `string[]` | Tiêu đề mục chưa đánh giá |
| `component_scores` | `object` | 5 tiêu chí 0–100 |
| `weights_used` | `object` | Trọng số đã áp dụng (tổng = 1) |
| `penalty` | `object` | Chi tiết trừ điểm |
| `reasons` | `object` | Một câu / tiêu chí cho HR |

`component_scores` / `weights_used` keys: `tech_skills`, `experience_depth`, `domain_semantic`, `education`, `language_cert`.

Chi tiết luật chấm: `docs/socring/rule scoring.md`, API: `docs/socring/05-scoring-api.md`.

---

## 6. Quy ước kiểu dữ liệu

| Loại | Trong JSON |
|------|------------|
| UUID | Chuỗi lowercase có dấu gạch |
| Datetime | ISO 8601, thường `+00:00` (UTC) |
| `gpa` | Chuỗi số thập phân |
| Mảng rỗng | `[]` — không `null` (trừ khi field optional object) |
| Trường v2 chưa enrich | `null` hoặc giá trị mặc định (`[]`, `false`, `0`) tùy field |

---

## 7. Giá trị enum thường gặp

**`processing_status`** (`CvProcessingStatus`): `pending`, `processing`, `completed`, `failed`, `review_required`, `embedding_failed`

**`error_reason`**: lý do lỗi khi `processing_status` là `failed` hoặc `embedding_failed` (null khi thành công / đang xử lý).

Sau extract + lưu chi tiết: **`status`** = `ACTIVE`, **`processing_status`** = `processing` (chờ embedding nền). Khi embed **thành công** → `processing_status` = `completed`, xóa `error_reason`. Embed **lỗi** → vẫn `processing`, ghi **`error_reason`** (CV vẫn `ACTIVE`).

**`status`** (`CvStatus`): `DRAFT`, `ACTIVE`, `ARCHIVED`, `CV_PASSED`, `CV_FAILED`, `INTERVIEW_PASSED`, `INTERVIEW_FAILED`, `HIRED`

**`employment_type`**: `FULL_TIME`, `PART_TIME`, `CONTRACT`, `INTERNSHIP`, `FREELANCE`

**`proficiency`**: `beginner`, `elementary`, `intermediate`, `advanced`, `fluent`, `native`

**`skill_type`** (`SkillType.name`): `FRONTEND`, `BACKEND`, `DATABASE`, `DEVOPS`, `DATA`, `MOBILE`, `TESTING`, `SOFT`, `OTHER`

**`file_type`**: `pdf`, `docx`, `doc`, `png`, `jpg`, `jpeg`, `webp`, `txt`, `other`

---

## 8. Trường chỉ đọc / không chỉnh qua PATCH

Do pipeline tính tự động — client **không** ghi đè qua `PartialUpdateCvRequestDTO`:

- `duration_months`, `skills_canonical`, `domains`, `technical_focus`, `depth_evaluation` (work/project)
- `has_public_repo`, `is_tech_major`, `gpa_scale`, `credibility_tier`, `canonical` (skill)
- `experience_stats`, `proven_skills`, `red_flags`
- `final_score`, `score`

Sau extraction, `CvEnrichmentService` và scoring orchestrator cập nhật các trường này.

---

## 9. Tài liệu liên quan

| Tài liệu | Nội dung |
|----------|----------|
| [05-api-and-dtos.md](./05-api-and-dtos.md) | Thay đổi DTO v2 trên API |
| [03-enrichment-service.md](./03-enrichment-service.md) | Cách tính các aggregate v2 |
| [../cv/upsert_cv.md](../cv/upsert_cv.md) | Luồng `UpsertCvDetailHandler` (một số ví dụ cũ có thể thiếu field v2) |
| [../cv/filter-api.md](../cv/filter-api.md) | `expand=full` trả cùng schema |