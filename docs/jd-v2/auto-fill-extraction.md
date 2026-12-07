# Auto-fill JD — Hướng dẫn Extract Service

Tài liệu này mô tả **contract** giữa API `POST /hiring-manager/jds/auto-fill` và extract service (LLM layer).  
Extract service nhận `description` thô và phải trả về đúng cấu trúc bên dưới để `hm_service.auto_fill()` có thể map sang `AutoFillJdResponse`.

**Đã hiện thực hóa:**
- Domain model: `src/modules/ai/extract/domain/extracted_jd.py` (`ExtractedJdData`)
- Gemini service: `src/modules/ai/extract/application/services/jd_extraction.py` (`JdExtractionService`)
- System prompt: `src/modules/ai/extract/system-prompt/system prompt jd.md`
- Mapping → `AutoFillJdResponse`: `HiringManagerJdService._to_auto_fill_response()`

---

## Luồng tổng quát

```
Frontend
  │  POST /hiring-manager/jds/auto-fill
  │  { "description": "<mô tả JD thô>" }
  ▼
hm_service.auto_fill(actor_id, dto)
  │
  ├─ Gọi JdExtractionService.extract(dto.description) — Gemini
  │    input : dto.description  (string)
  │    output: ExtractedJdData  (xem bên dưới)
  │
  └─ Map ExtractedJdData → AutoFillJdResponse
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

  "education": {
    "required_degree": "bachelor",
    "preferred_majors": ["Software Engineering", "Computer Science", "Information Technology"],
    "is_strict": false
  },

  "languages": [
    {
      "language": "English",
      "requirement_type": "preferred_reading",
      "min_level": "intermediate"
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
Suy luận từ **từ khóa cấp bậc** hoặc **thâm niên ghi rõ trong text**, trả `null` nếu không xác định.
(Khác với `experience_range` — số tháng chỉ lấy con số có thật, không suy diễn.)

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
| dạng OR — "A hoặc B" (chỉ cần một trong các lựa chọn) | 1 kỹ năng đại diện vào `must_have_skills`, còn lại `nice_to_have_skills` |

> **Vì sao:** hệ thống chưa có khái niệm nhóm thay thế (skill-group). Nếu tách cả nhóm thành must-have thì ứng viên chỉ biết 1 trong 2 bị coi là thiếu must-have và rớt oan. Giải pháp trung gian: kỹ năng đại diện (ưu tiên cái nêu đầu/chính) giữ vai trò bắt buộc, các lựa chọn còn lại thành lợi thế.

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

> **Lưu ý:** backend đối chiếu lại `canonical` qua bảng `src/shared/data/skill_synonyms.json` — bảng dùng chung với pipeline CV. Canonical LLM chỉ mang tính gợi ý; giá trị cuối cùng luôn nằm trong vocabulary của CV.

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
**Chỉ chọn từ vocabulary đóng dùng chung với CV** (matching JD↔CV dựa trên danh sách này):

`api_design` · `database_optimization` · `high_concurrency` · `microservices` ·  
`distributed_systems` · `message_queue` · `event_driven_architecture` ·  
`real_time_processing` · `data_pipeline` · `etl_pipeline` · `data_engineering` ·  
`data_analysis` · `data_visualization` · `ml_modeling` · `cloud_infrastructure` ·  
`devops` · `ci_cd` · `infrastructure_as_code` · `security` · `frontend` ·  
`frontend_performance` · `mobile` · `system_design` · `testing` · `background_jobs`

---

### `education`

`preferred_majors` chuẩn hóa tên ngành về tiếng Anh chuẩn (khớp `field_of_study` của CV):
CNTT → `Information Technology` · KTMT → `Computer Engineering` · Kỹ thuật phần mềm → `Software Engineering` · Khoa học máy tính → `Computer Science`.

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

`min_level` dùng **cùng scale proficiency với CV** (enum đóng):

| Văn bản gốc | `min_level` |
|---|---|
| "đọc tài liệu kỹ thuật tốt / technical reading" | `"intermediate"` |
| "giao tiếp tốt" | `"intermediate"` |
| "thành thạo / proficient" | `"advanced"` |
| "fluent / thông thạo" | `"fluent"` |
| không đề cập | `null` |

Giá trị hợp lệ: `beginner | elementary | intermediate | advanced | fluent | native`.

Nếu JD nêu chứng chỉ/thang điểm ("TOEIC 650+", "IELTS 6.0") — map mức, đừng trả null:
TOEIC ≥600 / IELTS ≥5.5 → `intermediate` · TOEIC ≥750 / IELTS ≥6.5 → `advanced` · TOEIC ≥900 / IELTS ≥7.5 → `fluent`.

### `certifications`
- Chỉ trích chứng chỉ JD nhắc tới ("AWS Certified Solutions Architect – Associate", "CKA", "PMP").
- Không suy ra chứng chỉ từ tech stack: JD có "Docker" không tự thêm "CKA"; có "AWS" không tự thêm "AWS Certified".
- Chứng chỉ ngôn ngữ (TOEIC/IELTS/TOEFL) xử lý ở `languages`, không đưa vào đây.

### `skills` (flat)
LLM không sinh danh sách `skills` flat — backend tự tổng hợp từ `must_have_skills` + `nice_to_have_skills`.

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
  "education": {
    "required_degree": "bachelor",
    "preferred_majors": ["Software Engineering", "Computer Science"],
    "is_strict": false
  },
  "languages": [
    {
      "language": "English",
      "requirement_type": "preferred_reading",
      "min_level": "intermediate"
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
| Trích xuất `description` | Backend dùng nguyên văn bản gốc HM gửi |
| Trích xuất `required_experience` (văn bản mô tả) | Không có trường tương ứng trong `AutoFillJdResponse` |
| Tính `scoring_weights` | Backend gán mặc định khi tạo JD chính thức |
| Điền `contact_info`, `benefits` | HR Manager bổ sung sau khi JD được tạo |
| Lưu kết quả vào DB | Backend không lưu, chỉ trả response để HM xem xét |
| Trả `id`, `status`, `created_by`, `created_at` | Chỉ có sau khi HM gọi POST `/` để tạo JD chính thức |
| Tính số tháng từ ngày/năm cụ thể | Backend Python tính |
| Validate business rules | Backend validate khi HM tạo JD chính thức |
