# API — Danh sách CV (filter, tìm kiếm, phân trang)

> **Trạng thái:** Đặc tả contract cho frontend. Backend triển khai theo tài liệu này.  
> **Phạm vi:** Tra cứu CV có cấu trúc trong hệ thống. Sort **theo độ khớp vector JD ↔ CV** (tùy chọn) dùng embedding đã lưu; cần **PostgreSQL + pgvector** và CV/JD đã chạy pipeline embed.

## Base URL

```
/api/v1/cvs
```

## Xác thực và quyền truy cập

| Yêu cầu | Mô tả |
| --- | --- |
| Header | `Authorization: Bearer <access_token>` (bắt buộc) |
| Content-Type | `application/json` |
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
| `recruitment_session_id` | UUID string | **Có** | — | Phiên tuyển dụng: **lọc** `cvs.recruitment_session_id = …`; khi `sort.field` = `jd_cv_similarity` dùng thêm để lấy `jd_id` từ `recruitment_sessions`. |
| `jd_cv_match_aggregate` | string | Không | `mean` | Chỉ áp dụng khi `sort.field` = `jd_cv_similarity`: `mean` — trung bình cosine similarity trên các **cặp** có đủ vector; `sum` — tổng các similarity. |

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
| `status` | string | Khớp chính xác. Giá trị: `draft`, `active`, `archived`, `cv_passed`, `cv_failed`, `interview_passed`, `interview_failed`. |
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
| `jd_cv_similarity` | Độ tương đồng cosine giữa vector JD (`recruitment_session_id` → `jd_id`) và vector CV. `recruitment_session_id` luôn có trong body; cần session tồn tại. Chỉ hỗ trợ khi DB là **PostgreSQL** (pgvector). **Không** trùng với `final_score` (rule-based). |
| `final_score` | Điểm chấm CV theo JD (`cvs.final_score`). CV chưa chấm (`NULL`) luôn **NULLS LAST** (sau cùng) dù `order` asc/desc. Xem [Scoring API](../socring/05-scoring-api.md). |

**Cặp vector JD ↔ CV dùng cho `jd_cv_similarity`** (mỗi cặp: similarity = `1 - cosine_distance`; thiếu một trong hai vector thì cặp không tính vào `pair_count`):

| JD (`jd_embeddings.embedding_type`) | CV (`cv_embeddings.embedding_type`) | Ghi chú |
| --- | --- | --- |
| `description` | `profile` | Mô tả JD vs hồ sơ tổng quan CV (title, level, proven skills, summary, …). |
| `skills` | `skills` | Kỹ năng yêu cầu vs kỹ năng ứng viên. |
| `requirements` | `experience` | Yêu cầu KN JD vs **MAX** cosine trên mọi chunk kinh nghiệm của CV. |
| `requirements` | `project` | Yêu cầu KN JD vs **MAX** cosine trên mọi chunk dự án của CV. |

`jd_cv_match_aggregate = mean`: điểm = trung bình các similarity của **các cặp có đủ cả hai vector** (0–4 cặp). `sum`: tổng các similarity đó. Response mỗi CV có thêm `jd_match` (xem dưới).

**Object `jd_match`** (chỉ khi `sort.field = jd_cv_similarity`):

| Trường | Kiểu | Mô tả |
| --- | --- | --- |
| `jd_id` | UUID string | JD của `recruitment_session_id` |
| `recruitment_session_id` | UUID string | Session trong request |
| `aggregate` | `mean` \| `sum` | Cách gộp điểm các cặp |
| `pair_count` | integer | Số cặp có đủ vector hai phía (0–4); dùng làm mẫu khi `aggregate = mean` |
| `score` | number \| null | Điểm tổng hợp; `null` nếu `pair_count = 0` |
| `pairs` | array (length **4**) | Giải thích từng cặp — schema: [jd-match-schema-mo-rong.md](../embedding/jd-match-schema-mo-rong.md) |

Mỗi `pairs[i]`:

| Trường | Mô tả |
| --- | --- |
| `pair` | `description_profile` \| `skills_skills` \| `requirements_experience` \| `requirements_project` |
| `similarity` | Cosine cặp đó; `null` nếu thiếu một vector |
| `included_in_aggregate` | `true` nếu cặp đếm vào `pair_count` / `score` |
| `jd_content` | Text đã embed phía JD (`jd_embeddings.content`) |
| `cv_content` | Text đã embed phía CV (`cv_embeddings.content`); cặp MAX = chunk thắng |
| `cv_chunk_index` | Chunk CV (cặp experience/project; còn lại thường `0`) |
| `cv_source_id` | `metadata.source_id` work/project nếu có |

Ví dụ `jd_match` (rút gọn):

```json
{
  "jd_id": "660e8400-e29b-41d4-a716-446655440002",
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
  "aggregate": "mean",
  "pair_count": 3,
  "score": 0.76,
  "pairs": [
    {
      "pair": "description_profile",
      "similarity": 0.81,
      "included_in_aggregate": true,
      "jd_content": "Vị trí: Backend Developer\nMô tả: ...",
      "cv_content": "Vị trí: Senior Backend | KN: 96 tháng\nTóm tắt: ...",
      "cv_chunk_index": 0,
      "cv_source_id": null
    },
    {
      "pair": "skills_skills",
      "similarity": 0.72,
      "included_in_aggregate": true,
      "jd_content": "Kỹ năng yêu cầu: python, redis",
      "cv_content": "Kỹ năng: python (60 tháng, proven), redis",
      "cv_chunk_index": 0,
      "cv_source_id": null
    },
    {
      "pair": "requirements_experience",
      "similarity": 0.75,
      "included_in_aggregate": true,
      "jd_content": "Kinh nghiệm: 2+ năm backend\nThời lượng: Tối thiểu 24 tháng",
      "cv_content": "Vị trí: Backend | Công ty: FPT\nMô tả: ...",
      "cv_chunk_index": 1,
      "cv_source_id": "aa0e8400-e29b-41d4-a716-446655440005"
    },
    {
      "pair": "requirements_project",
      "similarity": null,
      "included_in_aggregate": false,
      "jd_content": "Kinh nghiệm: 2+ năm backend\nThời lượng: Tối thiểu 24 tháng",
      "cv_content": null,
      "cv_chunk_index": null,
      "cv_source_id": null
    }
  ]
}
```

Cặp `requirements_*` dùng **cùng** `jd_content` (một vector JD `REQUIREMENTS`).

### Quy tắc kết hợp filter

0. **`recruitment_session_id`:** Luôn áp dụng — chỉ trả CV thuộc phiên đó (cột `cvs.recruitment_session_id`, gán khi upload/intake vào phiên).
   - Không lọc theo `gmail_cv_imports.intake_status`: CV nhập qua Gmail vẫn có trong kết quả nếu thuộc phiên và không bị loại bởi filter khác (xóa mềm, `search`, `cv.status`, v.v.).
1. **Giữa các nhóm object** (`cv`, `candidate`, `skills`, …): **AND**.
2. **`search`:** OR nội bộ (tên / email / SĐT); kết quả **AND** với các nhóm còn lại.
3. **`skills.items`:** **AND** giữa từng phần tử.
4. **Mảng trong `work_experience`, `education`, `project`, `certificate`:** OR trong mảng; CV khớp nhóm nếu có **ít nhất một** phần tử collection thỏa.

### Request body — ví dụ đầy đủ

```json
{
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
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

Body tối thiểu (chỉ phân trang — vẫn cần `recruitment_session_id`):

```json
{
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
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
      "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440001",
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
        "file_name": "cv-nguyen-van-a.pdf",
        "file_path": "/uploads/cv-nguyen-van-a.pdf",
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
        "employment_type": "FULL_TIME",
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
      },
      "jd_match": null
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
| `recruitment_session_id` | Phiên tuyển dụng gắn với CV (`cvs.recruitment_session_id`). |
| Các trường scalar CV + `candidate` + `cv_level` | Giống `CvDetailDTO` (gồm `error_reason` khi xử lý lỗi / `processing_status` = `failed`, …). |
| `primary_file` | File `is_primary = true`, hoặc `null` nếu không có. |
| `current_work` | Dòng `work_experiences` có `is_current = true`; nếu nhiều dòng, ưu tiên `start_date` mới nhất; không có thì `null`. |
| `skills_preview` | Tối đa **5** skill, ưu tiên `months_of_experience` giảm dần (phục vụ card list). |
| `counts` | Số phần tử từng collection (không trả full list). |
| `final_score` | `number \| null`. Điểm tổng 0–100 sau pipeline chấm; `null` khi đang xử lý hoặc chưa chấm được. **Không** có object `score` breakdown ở `expand=summary` — chỉ có ở detail (`GET /cvs/{id}` hoặc `expand=full`). |
| `jd_match` | `null` trừ khi request dùng `sort.field = jd_cv_similarity`. Khi có: `{ "jd_id", "recruitment_session_id", "aggregate", "pair_count", "score", "pairs" }` — `score` là mean/sum cosine trên các cặp có vector; `pairs` luôn **4** phần tử (`description_profile`, `skills_skills`, `requirements_experience`, `requirements_project`) mỗi cặp có `similarity`, `jd_content`, `cv_content` (text đã embed), và `cv_chunk_index` / `cv_source_id` cho cặp MAX. Chi tiết: [jd-match-schema-mo-rong.md](../embedding/jd-match-schema-mo-rong.md). |

### `expand=full`

Mỗi phần tử trong `data[]` là **`CvDetailDTO`** — cùng schema với [Upsert CV Detail](./upsert_cv.md) (nested đầy đủ: `files`, `work_experiences`, …) và **`final_score` + `score`** (breakdown chấm điểm khi đã chấm).

```json
{
  "success": true,
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440001",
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
      "languages": [ { "...": "LanguageDetailDTO[]" } ],
      "jd_match": null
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
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
  "page": 1,
  "page_size": 20
}
```

**Sort theo độ khớp vector với JD của một phiên tuyển dụng (PostgreSQL + embed):**

```http
POST /api/v1/cvs/filter HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
  "sort": { "field": "jd_cv_similarity", "order": "desc" },
  "jd_cv_match_aggregate": "mean",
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
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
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
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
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
  "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440000",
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
| 403 | `AUTHORIZATION_ERROR` | Token hợp lệ nhưng không có quyền xem CV trong hệ thống. |
| 422 | `VALIDATION_ERROR` | Body không hợp lệ (enum sai, `page` < 1, `page_size` > max, `expand` không thuộc `summary\|full`, `sort.field` / `sort.order` không hỗ trợ, thiếu `recruitment_session_id`, …). |
| 404 | — | `recruitment_session_id` không khớp bản ghi `recruitment_sessions` (vd. sort `jd_cv_similarity` cần resolve `jd_id`). |
| 501 | — | `sort.field` = `jd_cv_similarity` nhưng DB không phải PostgreSQL (pgvector). |
| 500 | `UNEXPECTED_ERROR` | Lỗi không mong đợi phía server. |

### Ví dụ — validation (422)

```json
{
  "type": "about:blank",
  "title": "Validation Error",
  "status": 422,
  "detail": "expand: Input should be 'summary' or 'full'",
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
| JD / semantic sort | `sort.field = jd_cv_similarity` + `recruitment_session_id`: join `jd_embeddings` / `cv_embeddings`, cosine qua pgvector; xem [Trường sort được phép](#trường-sort-được-phép). |
| Rule-based sort | `sort.field = final_score` — cột `cvs.final_score` (index); xem [05-scoring-api.md](../socring/05-scoring-api.md). |

---

## Liên quan

- Schema đầy đủ CV: [upsert_cv.md](./upsert_cv.md), `CvDetailDTO` trong `src/modules/cv/presentation/dtos/cv_detail.py`.
- Upload CV: [upload.md](./upload.md).
- Chấm điểm / breakdown: [rule scoring.md](../socring/rule scoring.md), [05-scoring-api.md](../socring/05-scoring-api.md).
- Tìm kiếm JD (semantic): tài liệu module `search` (khi có).
