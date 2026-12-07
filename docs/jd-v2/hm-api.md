# API Hiring Manager — JD v2

Prefix `/api/v1/hiring-manager/jds`.  
Auth: Bearer JWT, role `hiring_manager`. Các role khác nhận 403.

| Method | Path | Chức năng | Status |
|---|---|---|---|
| `POST` | `/hiring-manager/jds` | Tạo JD mới | 201 |
| `GET` | `/hiring-manager/jds` | Danh sách JD của mình | 200 |
| `POST` | `/hiring-manager/jds/auto-fill` | Trích xuất JD từ description thô | 200 |
| `GET` | `/hiring-manager/jds/{id}` | Chi tiết JD | 200 |
| `PATCH` | `/hiring-manager/jds/{id}` | Cập nhật nội dung JD | 200 |
| `POST` | `/hiring-manager/jds/{id}/submit` | Gửi JD cho HR | 200 |
| `DELETE` | `/hiring-manager/jds/{id}` | Xóa bản nháp | 200 |
| `GET` | `/hiring-manager/jds/{id}/pdf` | Xuất PDF JD | 200 |

---

## POST / — Tạo JD

HM điền thông tin chuyên môn. Thông tin liên lạc và phúc lợi để HR bổ sung sau.

**Request body:**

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
      { "name": "PostgreSQL", "canonical": "postgresql", "min_proficiency": "basic" }
    ],
    "nice_to_have_skills": [
      { "name": "Redis", "canonical": "redis" },
      { "name": "Docker", "canonical": "docker" }
    ]
  },
  "domains": ["Fintech", "SaaS"],
  "technical_focus": ["api_design", "database_optimization"],
  "description": "Phát triển và tối ưu hệ thống RESTful API...",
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

**Quy tắc:**
- `role` bắt buộc, tối đa 255 ký tự.
- `level` tối đa 50 ký tự.
- `skills_config.must_have_skills[].canonical` và `name` không được rỗng, tối đa 100 ký tự.
- `min_proficiency`: `basic` | `working` | `strong` | null.
- `domains` tối đa 20 phần tử, `technical_focus` tối đa 30.
- `description` tối đa 20.000 ký tự.
- `scoring_weights`: API không bắt buộc tổng = 1.0. Khi chấm CV, backend dùng weights này **chỉ nếu** tổng xấp xỉ `1.0` (±0.01); không thì fallback preset theo `level`, cuối cùng là MIDDLE — xem [rule scoring.md](../socring/rule%20scoring.md) Phụ lục B.
- Trường ngoài whitelist trả 422 (`extra='forbid'`).
- `status` luôn là `DRAFT` — không nhận từ client.
- `parse_status` luôn là `PENDING` khi tạo mới.

**Response 201:**
```json
{ "success": true, "data": { ...JdResponse... } }
```

---

## GET / — Danh sách JD

**Query params:**

| Param | Mặc định | Mô tả |
|---|---|---|
| `page` | 1 | ≥ 1 |
| `page_size` | 20 | 1–100 |
| `status` | (tất cả) | Lọc theo trạng thái JD |
| `search` | `""` | Tìm trong `role` và `description`, tối đa 200 ký tự |

Chỉ trả JD do HM đang đăng nhập tạo. Sắp xếp `created_at DESC`.

**Response:**
```json
{
  "success": true,
  "data": {
    "items": [ ...JdResponse... ],
    "total": 10,
    "page": 1,
    "page_size": 20
  }
}
```

---

## GET /{id} — Chi tiết

Chỉ trả JD do HM đang đăng nhập tạo. JD không tồn tại hoặc không phải của mình → 404.

---

## PATCH /{id} — Cập nhật nội dung

Chỉ ghi trường có mặt trong body (patch). Bỏ qua trường không gửi.

**Các trường có thể cập nhật:**
`role`, `level`, `workplace`, `experience_range`, `skills_config`, `domains`, `technical_focus`, `description`, `education`, `languages`, `certifications`, `scoring_weights`.

**Không thể cập nhật:** `benefits`, `contact_email`, `contact_phone`, `application_instructions` — đó là quyền của HR.

**Điều kiện:** JD phải đang ở `DRAFT` hoặc `REQUESTED_CHANGES`. Trạng thái khác → 409.

Body rỗng (không có trường nào) → 422.

---

## POST /{id}/submit — Gửi HR

Không cần body. Chuyển JD sang `PENDING_COMPLETION`.

**Validate trước khi submit:**
- `role` không được rỗng.
- `level` không được rỗng.

**Điều kiện trạng thái:**
- `DRAFT` hoặc `REQUESTED_CHANGES` → cho phép submit.
- `PENDING_COMPLETION` → idempotent, trả JD hiện tại, không thêm event.
- Trạng thái khác → 409.

**Sau khi submit:**
- `status` → `PENDING_COMPLETION`.
- Ghi audit event `SUBMITTED`.
- Gửi notification cho HR Manager.

---

## POST /auto-fill — Trích xuất JD từ description thô

HM gửi mô tả công việc thô, hệ thống tự động trích xuất và điền các trường JD.  
**Dữ liệu không được lưu vào DB** — HM xem xét kết quả rồi gọi `POST /` để tạo chính thức.

**Request body:**
```json
{
  "description": "Chúng tôi cần tuyển Backend Developer có ít nhất 2 năm kinh nghiệm với Python, FastAPI và PostgreSQL. Ưu tiên ứng viên biết Redis và Docker. Làm việc hybrid tại Hà Nội."
}
```

`description` tối thiểu 10 ký tự, tối đa 20.000 ký tự.

**Response 200:** `JdResponse` với các trường được trích xuất bởi Gemini (`JdExtractionService` — `src/modules/ai/extract/application/services/jd_extraction.py`). `id`, `created_by`, `created_at`, `updated_at` là giá trị tạm — không tồn tại trong DB. `description` trong response giữ nguyên văn bản gốc HM gửi. `scoring_weights` dùng mặc định; `benefits`/`contact_info` để HR bổ sung sau.

**Error codes riêng:**

| Code | Nguyên nhân |
|---|---|
| 502 | LLM trả dữ liệu không hợp lệ |
| 503 | Gemini chưa cấu hình API key / quá tải / timeout |

> Trích xuất thật (không còn hard-coded). Contract chi tiết với LLM: `docs/jd-v2/auto-fill-extraction.md`.

---

## DELETE /{id} — Xóa bản nháp

Chỉ được xóa JD ở trạng thái `DRAFT`.  
Bị chặn nếu JD đã có `recruitment_sessions` hoặc `jd_approval_events` liên quan → 409.  
Thành công: `{ "success": true, "message": "Đã xóa bản nháp JD." }`

---

## Error codes

| Code | Nguyên nhân |
|---|---|
| 401 | Chưa đăng nhập |
| 403 | Sai role |
| 404 | JD không tồn tại hoặc không thuộc HM |
| 409 | Sai trạng thái hoặc có dữ liệu liên quan |
| 422 | Dữ liệu không hợp lệ |
