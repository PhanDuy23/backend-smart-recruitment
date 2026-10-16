# API — Danh sách CV (filter, tìm kiếm, phân trang)

> **Trạng thái:** Đặc tả contract cho frontend. Backend triển khai theo tài liệu này.  
> **Phạm vi:** Tra cứu CV có cấu trúc trong tenant. **Không** bao gồm tìm kiếm semantic theo JD (module `search`).

## Base URL

```
/api/v1/cvs
```

## Xác thực và tenant

| Yêu cầu | Mô tả |
| --- | --- |
| Header | `Authorization: Bearer <access_token>` (bắt buộc) |
| Content-Type | `application/json` |
| Tenant | Lấy `tenant_id` từ JWT; chỉ trả CV thuộc tenant đó. Client **không** gửi `tenant_id` trong body. |
| Một dòng kết quả | **Một CV** — cùng ứng viên có nhiều CV sẽ xuất hiện nhiều dòng. |

---

## POST /api/v1/cvs/filter

**Mô tả:** Lấy danh sách CV có phân trang, tìm nhanh theo liên hệ, lọc theo tiêu chí HR, và tùy chọn mức độ chi tiết response. Toàn bộ điều kiện gửi trong **request body** (không dùng query string cho filter).

### Request body

Object gốc. Các nhóm filter là object con; field không gửi hoặc `null` = **bỏ qua** (không lọc theo nhóm đó).

#### Phân trang, hiển thị, sắp xếp (gốc)

| Field | Kiểu | Bắt buộc | Mặc định | Mô tả |
| --- | --- | --- | --- | --- |
| `page` | integer | Không | `1` | Trang hiện tại (bắt đầu từ 1). |
| `page_size` | integer | Không | `20` | Số CV mỗi trang. Tối đa `100` (cùng giới hạn `max_records_per_page` server). |
| `expand` | string | Không | `summary` | `summary` — payload gọn cho list/card. `full` — đúng cấu trúc `CvDetailDTO`. |
| `sort` | object | Không | `{ "field": "created_at", "order": "desc" }` | Sắp xếp. Xem [Trường sort được phép](#trường-sort-được-phép). |

**`sort`**

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `field` | string | Tên trường sort. |
| `order` | string | `asc` hoặc `desc`. |

#### Tìm nhanh (liên hệ ứng viên)

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `search` | string | Tìm **một lần** trên `candidate.full_name`, `candidate.email`, `candidate.phone_number`. So khớp **không phân biệt hoa thường**, **contains** (ILIKE). Các trường nối bằng **OR**. Chuỗi rỗng bỏ qua. |

Ví dụ: `"search": "0901"` khớp SĐT chứa `0901`; `"search": "nguyen@gmail"` khớp email hoặc tên.

#### `cv` — trường gốc CV

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `title` | string | Là **vị trí công việc**; contains trên `title`. |
| `status` | string | Khớp chính xác. Giá trị: `draft`, `active`, `archived`. |
| `processing_status` | string | Khớp chính xác. Giá trị: `pending`, `processing`, `completed`, `failed`. |
| `cv_level_name` | string | Contains trên `cv_level.name`. |
| `min_total_months` | number | `total_months_of_experience >= min_total_months`. |
| `max_total_months` | number | `total_months_of_experience <= max_total_months`. |
| `created_from` | number | Unix timestamp: `created_at >= giá trị`. |
| `created_to` | number | Unix timestamp: `created_at <= giá trị`. |
| `updated_from` | number | Unix timestamp: `updated_at >= giá trị`. |
| `updated_to` | number | Unix timestamp: `updated_at <= giá trị`. |

#### `candidate` — hồ sơ ứng viên

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `address` | string | Contains trên `candidate.address`. |
| `gender` | string | Khớp chính xác: `male`, `female`, `other`. |

#### `skills` — kỹ năng (AND + số năm tối thiểu)

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `items` | array | Danh sách điều kiện kỹ năng. **Tất cả** phần tử phải thỏa (**AND**). Mỗi phần tử — object `SkillFilterItem` (bảng dưới). Mảng rỗng bỏ qua. |

**`SkillFilterItem`**

| Field | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `name` | string | Có | Tên kỹ năng; contains trên `skills[].name`, không phân biệt hoa thường. |
| `min_months` | number | Không | Nếu có: `skills[].months_of_experience >= min_months`. Thiếu năm KN trên skill coi là không thỏa. |

#### `work_experience` — kinh nghiệm làm việc

Match nếu **ít nhất một** bản ghi `work_experiences` thỏa điều kiện nhóm (OR giữa các dòng kinh nghiệm).

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `companies` | mảng string | Contains trên `company_name`. CV khớp nếu **ít nhất một** công ty trong mảng khớp **ít nhất một** dòng kinh nghiệm (OR trong mảng). |

#### `education` — học vấn

Match nếu **ít nhất một** bản ghi `educations` thỏa điều kiện nhóm.

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `institutions` | mảng string | Contains trên `institution`. OR trong mảng, match bất kỳ dòng học vấn nào. |

#### `project` — dự án

Match nếu **ít nhất một** bản ghi `projects` thỏa điều kiện nhóm.

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `names` | mảng string | Contains trên `name`. OR trong mảng. |

#### `certificate` — chứng chỉ

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `names` | mảng string | Contains trên `name`. OR trong mảng; khớp nếu **ít nhất một** chứng chỉ thỏa **ít nhất một** giá trị trong mảng. |

#### `language` — ngoại ngữ

Match nếu **ít nhất một** bản ghi `languages` thỏa **tất cả** field được gửi trong object (AND nội bộ nhóm).

| Field | Kiểu | Mô tả |
| --- | --- | --- |
| `language` |mảng ngôn ngữ string | Contains trên `name` (vd. `English`). |


### Trường sort được phép

| `sort.field` | Mô tả |
| --- | --- |
| `created_at` | Thời điểm tạo CV. |
| `updated_at` | Cập nhật gần nhất. |
| `total_months_of_experience` | Tổng số năm KN. |
| `candidate_full_name` | Họ tên ứng viên. |

### Quy tắc kết hợp filter

1. **Giữa các nhóm object** (`cv`, `candidate`, `skills`, …): **AND**.
2. **`search`:** OR nội bộ (tên / email / SĐT); kết quả **AND** với các nhóm còn lại.
3. **`skills.items`:** **AND** giữa từng phần tử.
4. **Mảng trong `work_experience`, `education`, `project`, `certificate`:** OR trong mảng; CV khớp nhóm nếu có **ít nhất một** phần tử collection thỏa.

### Request body — ví dụ đầy đủ

```json
{
  "page": 1,
  "page_size": 20,
  "expand": "summary",
  "sort": {
    "field": "created_at",
    "order": "desc"
  },
  "search": "nguyen",
  "cv": {
    "title": "backend",
    "status": "active",
    "processing_status": "completed",
    "cv_level_name": "Senior",
    "min_total_months": 3,
    "max_total_months": 15
  },
  "candidate": {
    "address": "Ho Chi Minh",
    "gender": "male"
  },
  "skills": {
    "items": [
      { "name": "Python", "min_months": 3 },
      { "name": "PostgreSQL", "min_months": 2 }
    ]
  },
  "work_experience": {
    "companies": ["FPT", "VNG"]
  },
  "education": {
    "institutions": ["HCMUT", "HUST"]
  },
  "project": {
    "names": ["e-commerce"]
  },
  "certificate": {
    "names": ["AWS"]
  },
  "language": {
    "language": "English",
    "min_proficiency": "intermediate"
  }
}
```

Body tối thiểu (chỉ phân trang):

```json
{
  "page": 1,
  "page_size": 20
}
```

---

## Response thành công

HTTP `200 OK`. Wrapper thống nhất với các list API khác (`PaginatedResponse`).

**Định dạng thời gian trong response:** mọi field datetime (`created_at`, `updated_at`, `start_date`, `date_of_birth`, `available_from`, …) trả về **ISO 8601** (cùng semantics với cột DB), ví dụ `"2024-10-04T00:00:00"` hoặc `"2024-10-04T00:00:00+00:00"` nếu có timezone. Frontend tự format và quy đổi timezone. **Filter** `created_from` / `created_to` / … trong request vẫn dùng **Unix timestamp (giây, number)**.

### `expand=summary` (mặc định)

```json
{
  "success": true,
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "tenant_id": "660e8400-e29b-41d4-a716-446655440001",
      "title": "Senior Backend Engineer",
      "summary": "8+ years building scalable APIs...",
      "total_months_of_experience": "8.50",
      "expected_salary": "35000000",
      "currency": "VND",
      "available_from": "2025-01-01T00:00:00+00:00",
      "processing_status": "completed",
      "status": "active",
      "created_at": "2024-10-04T00:00:00",
      "updated_at": "2024-10-05T04:40:00",
      "candidate": {
        "id": "770e8400-e29b-41d4-a716-446655440002",
        "full_name": "Nguyen Van A",
        "email": "nguyenvana@gmail.com",
        "phone_number": "0901234567",
        "address": "Ho Chi Minh City",
        "date_of_birth": "1994-01-01T00:00:00+00:00",
        "gender": "male",
        "linked_in_url": "https://linkedin.com/in/nguyenvana",
        "github_url": "https://github.com/nguyenvana",
        "portfolio_url": null,
        "created_at": "2024-10-04T00:00:00",
        "updated_at": "2024-10-04T00:00:00"
      },
      "cv_level": {
        "id": "880e8400-e29b-41d4-a716-446655440003",
        "name": "Senior",
        "description": null,
        "order": 3,
        "created_at": "2024-10-04T00:00:00",
        "updated_at": "2024-10-04T00:00:00"
      },
      "primary_file": {
        "id": "990e8400-e29b-41d4-a716-446655440004",
        "cv_id": "550e8400-e29b-41d4-a716-446655440000",
        "tenant_id": "660e8400-e29b-41d4-a716-446655440001",
        "file_name": "cv-nguyen-van-a.pdf",
        "file_path": "/tenants/.../cv-nguyen-van-a.pdf",
        "file_type": "pdf",
        "file_size": 245760,
        "processing_status": "completed",
        "is_primary": true,
        "created_at": "2024-10-04T00:00:00",
        "updated_at": "2024-10-04T00:00:00"
      },
      "current_work": {
        "id": "aa0e8400-e29b-41d4-a716-446655440005",
        "company_name": "Tech Corp",
        "position": "Senior Backend Engineer",
        "employment_type": "full_time",
        "location": "Ho Chi Minh City",
        "start_date": "2021-01-01T00:00:00+00:00",
        "end_date": null,
        "is_current": true,
        "description": null,
        "responsibilities": null,
        "achievements": null,
        "created_at": "2024-10-04T00:00:00",
        "updated_at": "2024-10-04T00:00:00"
      },
      "skills_preview": [
        {
          "name": "Python",
          "skill_type": "TECHNICAL",
          "months_of_experience": "5.00"
        },
        {
          "name": "PostgreSQL",
          "skill_type": "TECHNICAL",
          "months_of_experience": "4.00"
        }
      ],
      "counts": {
        "files": 1,
        "work_experiences": 3,
        "educations": 1,
        "projects": 2,
        "certificates": 1,
        "skills": 12,
        "languages": 2
      }
    }
  ],
  "pagination": {
    "total": 128,
    "page": 1,
    "page_size": 20,
    "skip": 0
  }
}
```

**Ghi chú `CvListSummaryDTO`:**

| Trường | Mô tả |
| --- | --- |
| Các trường scalar CV + `candidate` + `cv_level` | Giống `CvDetailDTO`. |
| `primary_file` | File `is_primary = true`, hoặc `null` nếu không có. |
| `current_work` | Dòng `work_experiences` có `is_current = true`; nếu nhiều dòng, ưu tiên `start_date` mới nhất; không có thì `null`. |
| `skills_preview` | Tối đa **5** skill, ưu tiên `months_of_experience` giảm dần (phục vụ card list). |
| `counts` | Số phần tử từng collection (không trả full list). |

### `expand=full`

Mỗi phần tử trong `data[]` là **`CvDetailDTO`** — cùng schema với [Upsert CV Detail](./upsert_cv.md) (nested đầy đủ: `files`, `work_experiences`, `educations`, `projects`, `certificates`, `skills`, `languages`).

```json
{
  "success": true,
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "tenant_id": "660e8400-e29b-41d4-a716-446655440001",
      "title": "Senior Backend Engineer",
      "summary": "8+ years building scalable APIs...",
      "total_months_of_experience": "8.50",
      "expected_salary": "35000000",
      "currency": "VND",
      "available_from": "2025-01-01T00:00:00+00:00",
      "processing_status": "completed",
      "status": "active",
      "created_at": "2024-10-04T00:00:00",
      "updated_at": "2024-10-05T04:40:00",
      "candidate": { "...": "CandidateDTO" },
      "cv_level": { "...": "CvLevelDTO hoặc null" },
      "files": [ { "...": "CvFileDTO[]" } ],
      "work_experiences": [ { "...": "WorkExperienceDTO[]" } ],
      "educations": [ { "...": "EducationDTO[]" } ],
      "projects": [ { "...": "ProjectDTO[]" } ],
      "certificates": [ { "...": "CertificateDTO[]" } ],
      "skills": [ { "...": "SkillDetailDTO[]" } ],
      "languages": [ { "...": "LanguageDetailDTO[]" } ]
    }
  ],
  "pagination": {
    "total": 128,
    "page": 1,
    "page_size": 20,
    "skip": 0
  }
}
```

Chi tiết từng nested type: `src/modules/cv/presentation/dtos/`.

---

## Ví dụ request HTTP

**List mặc định (summary), trang 1:**

```http
POST /api/v1/cvs/filter HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "page": 1,
  "page_size": 20
}
```

**Tìm nhanh + active + Python ≥ 3 năm và PostgreSQL ≥ 2 năm:**

```http
POST /api/v1/cvs/filter HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "search": "nguyen",
  "cv": {
    "status": "active"
  },
  "skills": {
    "items": [
      { "name": "Python", "min_months": 3 },
      { "name": "PostgreSQL", "min_months": 2 }
    ]
  }
}
```

**Lọc công ty (bất kỳ kinh nghiệm nào), full detail:**

```http
POST /api/v1/cvs/filter HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "expand": "full",
  "sort": { "field": "updated_at", "order": "desc" },
  "cv": {
    "title": "backend",
    "min_total_months": 5
  },
  "work_experience": {
    "companies": ["fpt", "vng"]
  }
}
```

**CV xử lý lỗi:**

```http
POST /api/v1/cvs/filter HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "sort": { "field": "created_at", "order": "desc" },
  "cv": {
    "processing_status": "failed"
  }
}
```

---

## Lỗi

Body lỗi theo [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457). Header `X-Request-ID` luôn có khi server gắn correlation id.

### Bảng mã lỗi

| HTTP | `code` | Khi nào |
| --- | --- | --- |
| 401 | `AUTHENTICATION_ERROR` | Thiếu token, token hết hạn hoặc không hợp lệ. |
| 403 | `AUTHORIZATION_ERROR` | Token hợp lệ nhưng không có quyền xem CV trong tenant. |
| 422 | `VALIDATION_ERROR` | Body không hợp lệ (enum sai, `page` < 1, `page_size` > max, `expand` không thuộc `summary\|full`, `sort.field` / `sort.order` không hỗ trợ, …). |
| 500 | `UNEXPECTED_ERROR` | Lỗi không mong đợi phía server. |

### Ví dụ — validation (422)

```json
{
  "type": "about:blank",
  "title": "Validation Error",
  "status": 422,
  "detail": "Invalid input.",
  "instance": "urn:uuid:<request-id>",
  "code": "VALIDATION_ERROR",
  "errors": [
    {
      "detail": "Input should be 'summary' or 'full'",
      "pointer": "#/expand"
    }
  ]
}
```

### Ví dụ — chưa đăng nhập (401)

```json
{
  "type": "about:blank",
  "title": "Not authenticated",
  "status": 401,
  "detail": "Not authenticated",
  "instance": "urn:uuid:<request-id>",
  "code": "AUTHENTICATION_ERROR",
  "errors": null
}
```

---

## Ghi chú triển khai (backend)

| Hạng mục | Định hướng |
| --- | --- |
| Request DTO | `ListCvsFilterRequestDTO` — map 1:1 các object trong tài liệu này. |
| Response DTO | `CvListSummaryDTO` cho `expand=summary`; `CvDetailDTO` cho `expand=full`. |
| Hiệu năng | Mục tiêu đồ án: filter có cấu trúc **< 1 giây** (NFR-01.2). Ưu tiên query SQL/index trên cột filter; `expand=full` nên eager-load collection tránh N+1. |
| JD / semantic | Endpoint riêng trong module `search`; **không** gộp vào API này. |

---

## Liên quan

- Schema đầy đủ CV: [upsert_cv.md](./upsert_cv.md), `CvDetailDTO` trong `src/modules/cv/presentation/dtos/cv_detail.py`.
- Upload CV: [upload.md](./upload.md).
- Tìm kiếm JD (semantic): tài liệu module `search` (khi có).
