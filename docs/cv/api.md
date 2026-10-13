# API — Module Quản lý CV & Ứng viên

Tài liệu đặc tả các API endpoints của Module CV (`/api/v1/cvs`), phục vụ hiển thị danh sách CV Hub và màn hình/modal xem chi tiết CV.

---

## Base URL

```
/api/v1/cvs
```

Prefix này được định nghĩa tại `CV_PREFIX = '/cvs'` trong `src/modules/cv/presentation/endpoints.py` kết hợp với prefix toàn cục `/api/v1` của hệ thống.

---

## Danh sách Endpoints

| Method | Endpoint | Tên API | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/cvs` | **CV List** | Lấy danh sách tóm tắt CV (hiển thị trên thẻ CV Hub) |
| `GET` | `/api/v1/cvs/{id}` | **CV Detail** | Lấy chi tiết toàn bộ hồ sơ CV và ứng viên |
| `POST` | `/api/v1/cvs/upload` | **CV Upload & Extract** | Tải lên file CV và trích xuất AI (chi tiết xem [upload.md](upload.md)) |

---

## 1. GET /api/v1/cvs — Danh sách CV (CV List)

Lấy danh sách các hồ sơ CV trong hệ thống để hiển thị dạng thẻ (Cards) hoặc danh sách bảng trên màn hình CV Hub.

### 1.1. Request

* **Method:** `GET`
* **URL:** `/api/v1/cvs`
* **Query Parameters:**

| Tham số | Kiểu dữ liệu | Bắt buộc | Mặc định | Mô tả |
|---|---|---|---|---|
| `search` | `string` | Không | `null` | Từ khóa tìm kiếm (họ tên ứng viên, vị trí công việc, kỹ năng) |
| `status` | `string` | Không | `null` | Lọc theo trạng thái hồ sơ (`active`, `draft`, `archived`, `hired`, `rejected`) |
| `level` | `string` | Không | `null` | Lọc theo cấp bậc (`Intern`, `Fresher`, `Junior`, `Middle`, `Senior`, `Lead`) |
| `page` | `integer` | Không | `1` | Số trang (1-indexed) |
| `page_size` | `integer` | Không | `20` | Số lượng bản ghi mỗi trang |
| `tenant_id` | `UUID` | Không | `null` | Mã tenant cần lọc dữ liệu |

---

### 1.2. Response

#### `200 OK` — Thành công

Theo quy chuẩn `DataResponse<list[CVListItem]>` (hoặc `PaginatedResponse<CVListItem>`):

```json
{
  "success": true,
  "data": [
    {
      "id": "e0b8a2c4-3f71-4a1b-9e62-123456789abc",
      "candidate_id": "a1b2c3d4-e5f6-7a8b-9c0d-112233445566",
      "candidate_name": "Nguyễn Văn A",
      "role_title": "Frontend Developer",
      "level": "Middle",
      "years_of_experience": 2.5,
      "skills": [
        "React",
        "TypeScript",
        "TailwindCSS",
        "Next.js"
      ],
      "status": "active",
      "processing_status": "completed",
      "ai_match_score": 88.5,
      "email": "nguyenvana@example.com",
      "phone_number": "0987654321",
      "file_url": "/uploads/cvs/e0b8a2c4-3f71-4a1b-9e62-123456789abc/resume.pdf",
      "created_at": 1744540800.0,
      "updated_at": 1744540800.0
    }
  ],
  "pagination": {
    "total": 1,
    "page": 1,
    "page_size": 20,
    "skip": 0
  }
}
```

#### Bảng giải thích các trường trong item danh sách:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `string (UUID)` | ID duy nhất của CV |
| `candidate_id` | `string (UUID)` | ID của ứng viên sở hữu CV |
| `candidate_name` | `string` | Họ và tên ứng viên (hiển thị tiêu đề thẻ) |
| `role_title` | `string` | Vị trí công việc / Tiêu đề chuyên môn của CV |
| `level` | `string \| null` | Cấp bậc chuyên môn (`Junior`, `Middle`, `Senior`,...) |
| `years_of_experience` | `number \| null` | Tổng số năm kinh nghiệm làm việc |
| `skills` | `array[string]` | Danh sách tên các kỹ năng nổi bật |
| `status` | `string` | Trạng thái tuyển dụng (`active`, `draft`, `archived`, `hired`, `rejected`) |
| `processing_status` | `string` | Trạng thái bóc tách AI (`pending`, `processing`, `completed`, `failed`) |
| `ai_match_score` *(đề xuất)* | `number \| null` | Điểm phần trăm (%) phù hợp với JD do AI đánh giá |
| `email` *(đề xuất)* | `string \| null` | Email liên hệ nhanh của ứng viên |
| `phone_number` *(đề xuất)* | `string \| null` | Số điện thoại liên hệ nhanh |
| `file_url` *(đề xuất)* | `string \| null` | Đường dẫn file CV gốc để xem nhanh |
| `created_at` | `number (timestamp)` | Thời gian tạo CV (Unix timestamp tính bằng giây) |
| `updated_at` | `number (timestamp)` | Thời gian cập nhật gần nhất |

---

### 1.3. Lỗi có thể gặp

| Mã HTTP | Chi tiết | Nguyên nhân |
|---|---|---|
| `400 Bad Request` | `{"detail": "Invalid query parameters"}` | Tham số phân trang hoặc lọc không hợp lệ |
| `500 Internal Server Error` | `{"detail": "Internal server error"}` | Lỗi kết nối database hoặc server |

---

## 2. GET /api/v1/cvs/{id} — Chi tiết CV (CV Detail)

Lấy toàn bộ thông tin chi tiết một hồ sơ CV (kèm thông tin ứng viên, kỹ năng, ngoại ngữ, lịch sử làm việc, học vấn, dự án và tệp đính kèm) để hiển thị trên màn hình/modal chi tiết.

### 2.1. Request

* **Method:** `GET`
* **URL:** `/api/v1/cvs/{id}`
* **Path Parameters:**

| Tham số | Kiểu dữ liệu | Bắt buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | ✅ | Mã định danh duy nhất của CV cần xem chi tiết |

---

### 2.2. Response

#### `200 OK` — Thành công

Theo chuẩn `DataResponse<CvDetailDTO>`:

```json
{
  "success": true,
  "data": {
    "id": "e0b8a2c4-3f71-4a1b-9e62-123456789abc",
    "tenant_id": "00000000-0000-0000-0000-000000000000",
    "candidate_id": "a1b2c3d4-e5f6-7a8b-9c0d-112233445566",
    "title": "Frontend Developer",
    "summary": "Frontend Developer với hơn 2 năm kinh nghiệm thực chiến với ReactJS, Next.js và TypeScript. Đam mê tối ưu hóa trải nghiệm người dùng và hệ thống quản lý.",
    "level": "Middle",
    "total_years_of_experience": 2.5,
    "expected_salary": 25000000.0,
    "currency": "VND",
    "status": "active",
    "processing_status": "completed",
    "candidate": {
      "id": "a1b2c3d4-e5f6-7a8b-9c0d-112233445566",
      "full_name": "Nguyễn Văn A",
      "email": "nguyenvana@example.com",
      "phone_number": "0987654321",
      "address": "Cầu Giấy, Hà Nội, Việt Nam",
      "date_of_birth": 946684800.0,
      "gender": "male",
      "linked_in_url": "https://linkedin.com/in/nguyenvana",
      "github_url": "https://github.com/nguyenvana",
      "portfolio_url": "https://nguyenvana.dev"
    },
    "skills": [
      {
        "id": "sk-1",
        "name": "React",
        "skill_type": "TECHNICAL",
        "years_of_experience": 2.5
      },
      {
        "id": "sk-2",
        "name": "TypeScript",
        "skill_type": "TECHNICAL",
        "years_of_experience": 2.0
      },
      {
        "id": "sk-3",
        "name": "Giao tiếp nhóm",
        "skill_type": "SOFT",
        "years_of_experience": null
      }
    ],
    "languages": [
      {
        "name": "Tiếng Việt",
        "proficiency": "NATIVE",
        "certificate": null
      },
      {
        "name": "Tiếng Anh",
        "proficiency": "PROFESSIONAL",
        "certificate": "TOEIC 850"
      }
    ],
    "work_experiences": [
      {
        "id": "we-1",
        "company_name": "Công ty Công Nghệ ABC",
        "position": "Frontend Engineer",
        "start_date": "2023-01-01T00:00:00Z",
        "end_date": null,
        "is_current": true,
        "description": "Phát triển hệ thống Dashboard quản lý nội bộ bằng React và TypeScript.",
        "responsibilities": "- Xây dựng UI Component Library\n- Tích hợp RESTful API",
        "achievements": "Tăng tốc độ tải trang lên 35%"
      }
    ],
    "educations": [
      {
        "id": "edu-1",
        "institution_name": "Đại học Bách Khoa Hà Nội",
        "degree": "Kỹ sư",
        "field_of_study": "Công nghệ Thông tin",
        "start_date": "2018-09-01T00:00:00Z",
        "end_date": "2023-06-30T00:00:00Z",
        "gpa": 3.4,
        "description": "Tốt nghiệp loại Giỏi"
      }
    ],
    "projects": [
      {
        "id": "proj-1",
        "name": "Hệ thống Tuyển dụng Thông minh",
        "role": "Frontend Lead",
        "description": "Nền tảng quản lý hồ sơ và phân tích ứng viên bằng AI.",
        "project_url": "https://smart-recruitment.example.com",
        "github_url": "https://github.com/recruitment-app"
      }
    ],
    "certificates": [
      {
        "id": "cert-1",
        "name": "AWS Certified Cloud Practitioner",
        "issuing_organization": "Amazon Web Services",
        "issue_date": "2024-05-15T00:00:00Z",
        "credential_url": "https://aws.amazon.com/verification"
      }
    ],
    "files": [
      {
        "id": "file-1",
        "file_name": "CV_NguyenVanA_Frontend.pdf",
        "file_path": "/uploads/cvs/e0b8a2c4-3f71-4a1b-9e62-123456789abc/resume.pdf",
        "file_size": 1048576,
        "file_type": "PDF"
      }
    ],
    "ai_insights": {
      "match_score": 88.5,
      "strengths": [
        "Nền tảng lập trình Frontend vững chắc với React & TypeScript",
        "Có kinh nghiệm thực chiến phát triển ứng dụng Dashboard"
      ],
      "improvements": [
        "Cần bổ sung kiến thức về Unit Testing và CI/CD"
      ],
      "suggested_interview_questions": [
        "Bạn hãy giải thích cơ chế re-render trong React và cách tối ưu hiệu năng?",
        "Kinh nghiệm làm việc với TypeScript nâng cao (Generics, Mapped Types)?"
      ]
    },
    "created_at": 1744540800.0,
    "updated_at": 1744540800.0
  }
}
```

---

### 2.3. Cấu trúc các đối tượng con (Nested Entities)

#### Candidate (`candidate`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID của ứng viên |
| `full_name` | `string` | Họ và tên đầy đủ |
| `email` | `string \| null` | Địa chỉ email |
| `phone_number` | `string \| null` | Số điện thoại |
| `address` | `string \| null` | Địa chỉ cư trú |
| `date_of_birth` | `number \| null` | Ngày sinh (timestamp) |
| `gender` | `string \| null` | Giới tính (`male`, `female`, `other`) |
| `linked_in_url` | `string \| null` | Đường dẫn trang LinkedIn cá nhân |
| `github_url` | `string \| null` | Đường dẫn GitHub cá nhân |
| `portfolio_url` | `string \| null` | Trang web / Portfolio cá nhân |

#### Work Experience (`work_experiences[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID bản ghi kinh nghiệm |
| `company_name` | `string` | Tên công ty / tổ chức |
| `position` | `string` | Chức danh / vị trí đảm nhiệm |
| `start_date` | `string (ISO 8601)` | Thời gian bắt đầu |
| `end_date` | `string \| null` | Thời gian kết thúc (`null` nếu đang làm việc) |
| `is_current` | `boolean` | Đang làm việc tại công ty này |
| `description` | `string \| null` | Mô tả tổng quát công việc |
| `responsibilities` | `string \| null` | Trách nhiệm chính |
| `achievements` | `string \| null` | Thành tích đạt được |

#### Education (`educations[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID bản ghi học vấn |
| `institution_name` | `string` | Tên trường đại học / học viện / cơ sở đào tạo |
| `degree` | `string \| null` | Bằng cấp (Cử nhân, Kỹ sư, Thạc sĩ,...) |
| `field_of_study` | `string \| null` | Ngành học / chuyên ngành đào tạo |
| `start_date` | `string (ISO 8601)` | Năm/ngày bắt đầu |
| `end_date` | `string \| null` | Năm/ngày tốt nghiệp |
| `gpa` | `number \| null` | Điểm trung bình tốt nghiệp (GPA) |

#### Skills (`skills[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID kỹ năng |
| `name` | `string` | Tên kỹ năng (ví dụ: `React`, `Docker`, `Lãnh đạo`) |
| `skill_type` | `string` | Phân loại (`TECHNICAL` hoặc `SOFT`) |
| `years_of_experience` | `number \| null` | Số năm kinh nghiệm áp dụng kỹ năng |

#### Languages (`languages[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `name` | `string` | Tên ngôn ngữ (ví dụ: `Tiếng Anh`, `Tiếng Nhật`) |
| `proficiency` | `string` | Mức độ thành thạo (`ELEMENTARY`, `INTERMEDIATE`, `PROFESSIONAL`, `NATIVE`) |
| `certificate` | `string \| null` | Chứng chỉ ngoại ngữ (IELTS 7.5, JLPT N2,...) |

#### Certificates (`certificates[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID chứng chỉ |
| `name` | `string` | Tên chứng chỉ chuyên môn |
| `issuing_organization` | `string \| null` | Tổ chức / đơn vị cấp |
| `issue_date` | `string (ISO 8601)` | Ngày cấp chứng chỉ |
| `credential_url` | `string \| null` | Đường dẫn xác thực chứng chỉ trực tuyến |

#### Projects (`projects[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID dự án |
| `name` | `string` | Tên dự án |
| `role` | `string \| null` | Vai trò trong dự án |
| `description` | `string \| null` | Mô tả chi tiết dự án & công nghệ sử dụng |
| `project_url` | `string \| null` | Đường dẫn xem trang web dự án trực tiếp |
| `github_url` | `string \| null` | Đường dẫn mã nguồn GitHub của dự án |

#### Files (`files[]`)
| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `UUID` | ID file đính kèm |
| `file_name` | `string` | Tên file gốc |
| `file_path` | `string` | Đường dẫn lưu trữ file trên server / storage |
| `file_size` | `integer` | Kích thước file tính bằng bytes |
| `file_type` | `string` | Định dạng file (`PDF`, `DOCX`,...) |

---

### 2.4. Lỗi có thể gặp

| Mã HTTP | Chi tiết | Nguyên nhân |
|---|---|---|
| `400 Bad Request` | `{"detail": "Invalid CV ID format"}` | Giá trị `{id}` truyền vào không phải định dạng UUID hợp lệ |
| `404 Not Found` | `{"detail": "CV not found"}` | Không tìm thấy CV với ID tương ứng trong hệ thống |
| `500 Internal Server Error` | `{"detail": "Internal server error"}` | Lỗi hệ thống server hoặc database |
