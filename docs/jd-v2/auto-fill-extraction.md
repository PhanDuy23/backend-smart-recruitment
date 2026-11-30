# Auto-fill JD — Hướng dẫn Extract Service

Tài liệu này mô tả **contract** giữa API `POST /hiring-manager/jds/auto-fill` và extract service (LLM layer).  
Extract service nhận `description` thô và phải trả về đúng cấu trúc bên dưới để `hm_service.auto_fill()` có thể map sang `JdResponse`.

---

## Luồng tổng quát

```
Frontend
  │  POST /hiring-manager/jds/auto-fill
  │  { "description": "<mô tả JD thô>" }
  ▼
hm_service.auto_fill(dto)
  │
  ├─ Gọi extract service (LLM)
  │    input : dto.description  (string)
  │    output: ExtractedJdData  (xem bên dưới)
  │
  └─ Map ExtractedJdData → JdResponse
       (không lưu DB, trả thẳng cho frontend)
```

---

## Input

Extract service nhận **một chuỗi văn bản** là mô tả công việc thô — có thể là:
- Mô tả copy từ website tuyển dụng
- Email nội bộ mô tả yêu cầu tuyển dụng
- Ghi chú tóm tắt của Hiring Manager

**Không có cấu trúc cố định.** Extract service phải suy luận từ ngữ cảnh.

---

## Output — `ExtractedJdData`

Extract service phải trả về JSON khớp với cấu trúc sau.  
Các trường nullable có thể bỏ qua nếu không tìm thấy thông tin trong văn bản.  
`scoring_weights` **không trích xuất** — backend tự gán giá trị mặc định.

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
      { "name": "Python", "canonical": "python", "min_proficiency": "working" },
      { "name": "FastAPI", "canonical": "fastapi", "min_proficiency": "working" },
      { "name": "PostgreSQL", "canonical": "postgresql", "min_proficiency": "basic" },
      { "name": "Redis", "canonical": "redis", "min_proficiency": null }
    ],
    "nice_to_have_skills": [
      { "name": "Docker", "canonical": "docker" },
      { "name": "Kubernetes", "canonical": "kubernetes" }
    ]
  },

  "domains": ["Fintech", "SaaS"],
  "technical_focus": ["api_design", "database_optimization", "high_concurrency"],

  "description": "Phát triển và duy trì các RESTful API phục vụ hệ thống thanh toán nội bộ...",
  "required_experience": "Tối thiểu 2 năm kinh nghiệm backend với Python hoặc tương đương.",

  "education": {
    "required_degree": "bachelor",
    "preferred_majors": ["Software Engineering", "Computer Science", "Information Technology"],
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
  }
}
```

---

## Quy tắc trích xuất

### `role`
Bắt buộc. Tên vị trí ngắn gọn, chuẩn hóa tiếng Anh.

| Văn bản gốc | `role` |
|---|---|
| "tuyển lập trình viên Python" | `"Backend Developer"` |
| "cần Senior iOS Engineer" | `"iOS Engineer"` |
| "Data Engineer, chuyên ETL pipeline" | `"Data Engineer"` |

---

### `level`
Suy luận từ từ khóa hoặc số năm kinh nghiệm, trả `null` nếu không xác định.

| Từ khóa / Số năm | `level` |
|---|---|
| intern / thực tập / 0 năm | `"Intern"` |
| fresher / mới ra trường / dưới 1 năm | `"Fresher"` |
| junior / 1–2 năm | `"Junior"` |
| middle / 2–4 năm | `"Middle"` |
| senior / 5+ năm | `"Senior"` |
| lead / team lead / tech lead | `"Lead"` |

---

### `experience_range`
Chỉ chuyển đổi sang tháng, **không suy luận** nếu văn bản không có số cụ thể.

| Văn bản gốc | `min_experience_months` | `max_experience_months` |
|---|---|---|
| "2–4 năm" | `24` | `48` |
| "ít nhất 3 năm" | `36` | `null` |
| "dưới 2 năm" | `0` | `24` |
| "18 tháng trở lên" | `18` | `null` |
| không đề cập | `null` | `null` |

---

### `skills_config`

**Phân loại must-have / nice-to-have:**

| Từ khóa trong văn bản | Loại |
|---|---|
| yêu cầu / bắt buộc / required / must / cần có / mandatory | `must_have_skills` |
| ưu tiên / là lợi thế / nice to have / preferred / plus / bonus | `nice_to_have_skills` |
| không rõ | `must_have_skills` (mặc định) |

**Chuẩn hóa `canonical`** — lowercase, bỏ dấu, bỏ ký tự đặc biệt:

| `name` | `canonical` |
|---|---|
| `PostgreSQL` | `postgresql` |
| `C#` | `csharp` |
| `.NET Core` / `ASP.NET` | `dotnet` |
| `ReactJS` / `React.js` | `react` |
| `Node.js` | `nodejs` |
| `Vue.js` | `vuejs` |
| `AWS` | `aws` |
| `Google Cloud` / `GCP` | `gcp` |
| `CI/CD` | `cicd` |

**Suy luận `min_proficiency`:**

| Từ khóa | `min_proficiency` |
|---|---|
| hiểu biết / basic knowledge / familiar | `"basic"` |
| kinh nghiệm / experience / working knowledge | `"working"` |
| thành thạo / proficient / expert / strong | `"strong"` |
| không đề cập | `null` |

---

### `domains`
Lĩnh vực nghiệp vụ của **sản phẩm / công ty**, không phải stack kỹ thuật.

| Từ khóa gợi ý | `domain` |
|---|---|
| ví điện tử / thanh toán / ngân hàng | `"Fintech"` |
| bán hàng online / thương mại điện tử | `"E-commerce"` |
| bệnh viện / y tế / dược | `"Healthcare"` |
| phần mềm dịch vụ / B2B platform | `"SaaS"` |
| giáo dục / học trực tuyến | `"EdTech"` |
| vận chuyển / logistics | `"Logistics"` |
| bất động sản | `"PropTech"` |

Trả `[]` nếu không xác định được.

---

### `technical_focus`
Mảng kỹ thuật trọng tâm của vị trí, dùng **snake_case**.  
Chọn từ danh sách gợi ý sau, có thể thêm nếu phù hợp:

`api_design` · `database_optimization` · `high_concurrency` · `microservices` ·  
`ci_cd` · `cloud_infrastructure` · `mobile_development` · `data_pipeline` ·  
`security` · `realtime_systems` · `frontend_performance` · `machine_learning` ·  
`devops` · `infrastructure_as_code` · `event_driven_architecture`

---

### `education`

| Văn bản gốc | `required_degree` | `is_strict` |
|---|---|---|
| "bằng đại học ngành CNTT" | `"bachelor"` | `false` |
| "bắt buộc tốt nghiệp đại học" | `"bachelor"` | `true` |
| "ưu tiên thạc sĩ" | `"master"` | `false` |
| "cao đẳng hoặc đại học" | `"college"` | `false` |
| "không yêu cầu bằng cấp" | `"none"` | `false` |

---

### `languages`

| Văn bản gốc | `requirement_type` |
|---|---|
| "yêu cầu tiếng Anh / English required" | `"required"` |
| "giao tiếp tiếng Anh tốt / communicate in English" | `"preferred_communication"` |
| "đọc tài liệu kỹ thuật tiếng Anh / read technical docs" | `"preferred_reading"` |
| không đề cập | bỏ qua, trả `[]` |

---

## Ví dụ đầy đủ

**Input:**
```
Công ty Fintech đang tìm kiếm Backend Developer (Middle level) để tham gia phát triển
hệ thống xử lý giao dịch thanh toán tốc độ cao.

Yêu cầu bắt buộc:
- Python 3.10+, thành thạo FastAPI hoặc Django REST Framework
- PostgreSQL, có kinh nghiệm tối ưu query phức tạp
- Redis cho caching và message queue
- Kinh nghiệm 2-4 năm backend

Ưu tiên có thêm:
- Docker & Kubernetes
- Quen làm việc với hệ thống xử lý nhiều concurrent request
- AWS hoặc GCP

Hình thức: Full-time, hybrid 3 ngày/tuần tại văn phòng TP.HCM.
Tiếng Anh đọc tài liệu kỹ thuật.
Tốt nghiệp đại học ngành Kỹ thuật phần mềm hoặc tương đương.
```

**Output:**
```json
{
  "role": "Backend Developer",
  "level": "Middle",
  "workplace": {
    "employment_type": "FULL_TIME",
    "work_mode": "HYBRID",
    "work_location": "TP.HCM"
  },
  "experience_range": {
    "min_experience_months": 24,
    "max_experience_months": 48
  },
  "skills_config": {
    "must_have_skills": [
      { "name": "Python", "canonical": "python", "min_proficiency": "strong" },
      { "name": "FastAPI", "canonical": "fastapi", "min_proficiency": "working" },
      { "name": "Django REST Framework", "canonical": "django_rest_framework", "min_proficiency": "working" },
      { "name": "PostgreSQL", "canonical": "postgresql", "min_proficiency": "working" },
      { "name": "Redis", "canonical": "redis", "min_proficiency": "working" }
    ],
    "nice_to_have_skills": [
      { "name": "Docker", "canonical": "docker" },
      { "name": "Kubernetes", "canonical": "kubernetes" },
      { "name": "AWS", "canonical": "aws" },
      { "name": "GCP", "canonical": "gcp" }
    ]
  },
  "domains": ["Fintech"],
  "technical_focus": ["api_design", "database_optimization", "high_concurrency"],
  "description": "Công ty Fintech đang tìm kiếm Backend Developer (Middle level) để tham gia phát triển hệ thống xử lý giao dịch thanh toán tốc độ cao.",
  "required_experience": "2-4 năm kinh nghiệm backend.",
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
    "preferred": []
  }
}
```

---

## Những gì extract service KHÔNG làm

| Không làm | Ai xử lý |
|---|---|
| Tính `scoring_weights` | Backend gán mặc định |
| Điền `contact_info`, `benefits` | HR Manager bổ sung sau |
| Lưu kết quả vào DB | Backend không lưu, chỉ trả response |
| Trả `id`, `created_by`, `created_at` | Backend tự sinh giá trị tạm |
| Tính số tháng từ ngày/năm cụ thể | Backend Python tính |
| Validate business rules | Backend validate khi HM tạo JD chính thức |
