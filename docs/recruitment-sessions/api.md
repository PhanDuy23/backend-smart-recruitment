# API Phiên tuyển dụng (Recruitment Sessions)

Tài liệu đặc tả toàn bộ API quản lý phiên tuyển dụng (`recruitment_sessions`) ở backend.

- **Base path prefix**: `/api/v1/recruitment-sessions`
- **Xác thực**: Bắt buộc Bearer JWT token trên header `Authorization: Bearer <token>`.
- **Phân quyền vai trò (RBAC)**:
  - `HR_MANAGER`: Vai trò duy nhất có quyền mở phiên, điều phối phân công HR phụ trách, cập nhật chỉ tiêu / hạn nộp, đóng phiên và xóa phiên.
  - `HR`: Xem danh sách phiên tuyển dụng (lọc các phiên được phân công cho mình) và xem chi tiết phiên để tiếp nhận hồ sơ.
  - `HIRING_MANAGER`: Xem danh sách và chi tiết các phiên thuộc JD chuyên môn do mình tạo.
  - `ADMIN`: **Không có quyền truy cập** các API này (Admin chỉ quản lý tài khoản và cấu hình hệ thống, không tham gia nghiệp vụ tuyển dụng).

---

## 1. Cấu trúc bảng dữ liệu `recruitment_sessions`

Dựa trên cấu trúc bảng cơ sở dữ liệu thực tế:

| Tên cột | Kiểu dữ liệu | Bắt buộc (Not Null) | Mặc định | Ý nghĩa & Ràng buộc |
| --- | --- | --- | --- | --- |
| `id` | UUID | Có | `gen_random_uuid()` | Khóa chính của phiên tuyển dụng. |
| `jd_id` | UUID | Có | | Khóa ngoại tới `job_descriptions.id` (`ondelete='RESTRICT'`). JD phải ở trạng thái `APPROVED` (hoặc `COMPLETED`). |
| `hiring_manager_id` | UUID | Có | | Khóa ngoại tới `users.id` (`ondelete='RESTRICT'`). Tài khoản quản lý chuyên môn, bắt buộc role `HIRING_MANAGER`. |
| `department_id` | UUID | Không | `NULL` | ID phòng ban (dự phòng cho module phòng ban, hiện chưa có bảng FK). |
| `assigned_hr_id` | UUID | Không | `NULL` | Khóa ngoại tới `users.id` (`ondelete='SET NULL'`). Chuyên viên tuyển dụng phụ trách phiên, bắt buộc role `HR`. Khi tài khoản HR bị xóa, trường này tự động chuyển `NULL` để không gián đoạn phiên. |
| `sla_due_at` | TIMESTAMPTZ | Không | `NULL` | Hạn chót hoàn thành chỉ tiêu tuyển dụng (SLA). |
| `application_deadline` | TIMESTAMPTZ | Không | `NULL` | Hạn chót nhận hồ sơ ứng tuyển. Sau mốc này, email sync tự động coi phiên hết hạn nhận CV. |
| `status` | VARCHAR(10) | Có | `'OPEN'` | Trạng thái phiên: `'OPEN'` (Đang tuyển) hoặc `'CLOSED'` (Đã đóng). Check constraint `session_status`. |
| `intake_code` | VARCHAR(40) | Không | `NULL` | Mã tiếp nhận hồ sơ qua email (ví dụ: `be001`, `fe001`, `sale001`). Duy nhất toàn hệ thống (`UNIQUE`), chuẩn hóa chữ thường, dùng định tuyến CV gửi qua `<mailbox>+<intake_code>@gmail.com` hoặc `[INTAKE_CODE]` trong tiêu đề. |
| `headcount` | INT4 | Có | `1` | Số lượng nhân sự cần tuyển cho đợt này. Check constraint `headcount > 0`. |
| `salary_min` | NUMERIC(18, 2) | Không | `NULL` | Mức lương tối thiểu đề xuất. Check constraint `salary_min >= 0`. |
| `salary_max` | NUMERIC(18, 2) | Không | `NULL` | Mức lương tối đa đề xuất. Check constraint `salary_max >= 0` và `salary_max >= salary_min` (khi cùng có giá trị). |
| `currency` | VARCHAR(3) | Không | `NULL` | Mã tiền tệ quốc tế viết hoa 3 chữ cái (ví dụ: `VND`, `USD`). Bắt buộc khi có nhập ít nhất một trong hai mức lương `salary_min` hoặc `salary_max`. |
| `created_at` | TIMESTAMPTZ | Có | `now()` | Thời điểm tạo phiên tuyển dụng. |
| `updated_at` | TIMESTAMPTZ | Có | `now()` | Thời điểm cập nhật cuối cùng (tự động cập nhật qua ORM). |

---

## 2. Bảng tổng hợp API

| Method | Endpoint | Quyền hạn (Role) | Chức năng |
| --- | --- | --- | --- |
| `POST` | `/api/v1/recruitment-sessions` | `HR_MANAGER` | Mở phiên tuyển dụng mới cho một JD đã duyệt |
| `GET` | `/api/v1/recruitment-sessions` | `HR_MANAGER`, `HR`, `HIRING_MANAGER` | Lấy danh sách phiên tuyển dụng (phân trang, lọc, tìm kiếm) |
| `GET` | `/api/v1/recruitment-sessions/{id}` | `HR_MANAGER`, `HR`, `HIRING_MANAGER` | Xem chi tiết thông tin một phiên tuyển dụng |
| `PATCH` | `/api/v1/recruitment-sessions/{id}` | `HR_MANAGER` | Cập nhật thông tin phiên (phân công HR, chỉ tiêu, hạn nộp, lương) |
| `POST` | `/api/v1/recruitment-sessions/{id}/close` | `HR_MANAGER` | Đóng phiên tuyển dụng (`OPEN` → `CLOSED`) |
| `DELETE` | `/api/v1/recruitment-sessions/{id}` | `HR_MANAGER` | Xóa phiên tuyển dụng (chỉ khi chưa có CV/hồ sơ liên kết) |
| `GET` | `/api/v1/recruitment-sessions/{identity}/cvs` | `HR_MANAGER`, `HR`, `HIRING_MANAGER` | Danh sách CV đã intake vào phiên (Gmail/manual qua `gmail_cv_imports`) |
| `GET` | `/api/v1/recruitment-sessions/{identity}/jd/pdf` | Xem phiên | Xuất PDF JD đăng tuyển |

---

## 3. Chi tiết từng API

### 3.1. Tạo phiên tuyển dụng mới

- **Endpoint**: `POST /api/v1/recruitment-sessions`
- **Quyền hạn**: Duy nhất `HR_MANAGER`.
- **Mục đích**: Mở đợt tuyển dụng sau khi JD đã được phê duyệt (`APPROVED` hoặc `COMPLETED`).

#### Request Body (JSON)
```json
{
  "jd_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
  "hiring_manager_id": "987fcdeb-51a2-43f7-9876-ba0987654321",
  "assigned_hr_id": "12345678-1234-1234-1234-123456789abc",
  "department_id": null,
  "intake_code": "be001",
  "headcount": 2,
  "salary_min": 15000000,
  "salary_max": 25000000,
  "currency": "VND",
  "sla_due_at": "2026-11-30T17:00:00Z",
  "application_deadline": "2026-11-20T23:59:59Z"
}
```

#### Quy tắc kiểm tra (Validation Rules):
1. `jd_id`: Bắt buộc. Phải tồn tại trong bảng `job_descriptions`. Trạng thái của JD phải là `APPROVED` hoặc `COMPLETED`. Nếu JD còn đang `DRAFT` hay `PENDING_COMPLETION`, trả lỗi `409 Conflict`.
2. `hiring_manager_id`: Tùy chọn. Nếu không truyền, hệ thống tự động gán theo trường `created_by` của JD. Nếu truyền, phải tồn tại trong `users`, `is_active = true` và có role `HIRING_MANAGER`.
3. `assigned_hr_id`: Tùy chọn. Nếu truyền, tài khoản phải tồn tại trong `users`, `is_active = true` và có role `HR`.
4. `intake_code`: Tùy chọn. Nếu có:
   - Tự động chuẩn hóa về chữ thường (`trim().toLowerCase()`).
   - Chỉ gồm chữ cái thường, số, gạch nối, gạch dưới: regex `^[a-z0-9_-]{2,40}$`.
   - Phải là duy nhất toàn hệ thống (không trùng lặp với phiên khác).
5. `headcount`: Bắt buộc, số nguyên > 0, mặc định là 1.
6. `salary_min`, `salary_max`, `currency`:
   - Nếu có `salary_min`, phải >= 0.
   - Nếu có `salary_max`, phải >= 0.
   - Nếu có cả 2: `salary_max >= salary_min`.
   - Nếu có nhập `salary_min` hoặc `salary_max`: `currency` là bắt buộc, viết hoa 3 ký tự (ví dụ: `VND`, `USD`).
7. `application_deadline`, `sla_due_at`: Phải là định dạng ISO-8601 hợp lệ.

#### Response thành công (`201 Created`):
```json
{
  "success": true,
  "data": {
    "id": "e4b5c6d7-e8f9-4a1b-2c3d-4e5f6a7b8c9d",
    "jd_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
    "jd_role": "Backend Developer",
    "hiring_manager": {
      "id": "987fcdeb-51a2-43f7-9876-ba0987654321",
      "fullname": "Nguyễn Văn HM",
      "email": "hm@example.com"
    },
    "assigned_hr": {
      "id": "12345678-1234-1234-1234-123456789abc",
      "fullname": "Trần Thị HR",
      "email": "hr@example.com"
    },
    "department_id": null,
    "intake_code": "be001",
    "headcount": 2,
    "salary_min": "15000000.00",
    "salary_max": "25000000.00",
    "currency": "VND",
    "sla_due_at": "2026-11-30T17:00:00+00:00",
    "application_deadline": "2026-11-20T23:59:59+00:00",
    "status": "OPEN",
    "created_at": "2026-10-30T09:00:00+00:00",
    "updated_at": "2026-10-30T09:00:00+00:00"
  }
}
```

---

### 3.2. Lấy danh sách phiên tuyển dụng

- **Endpoint**: `GET /api/v1/recruitment-sessions`
- **Quyền hạn**: `HR_MANAGER`, `HR`, `HIRING_MANAGER`. (Admin bị chặn 403).
- **Phân quyền truy cập dữ liệu**:
  - `HR_MANAGER`: Xem toàn bộ các phiên tuyển dụng trong công ty ("hiện tất").
  - `HR`: Chỉ thấy các phiên tuyển dụng được phân công cho chính họ (`assigned_hr_id = current_user.id`).
  - `HIRING_MANAGER`: Thấy các phiên tuyển dụng liên quan đến họ (họ là người phụ trách chuyên môn `hiring_manager_id = current_user.id` hoặc JD do họ tạo `created_by = current_user.id`).

#### Query Parameters:
| Tham số | Kiểu | Mặc định | Mô tả |
| --- | --- | --- | --- |
| `page` | Integer | `1` | Số trang (>= 1). |
| `page_size` | Integer | `20` | Số lượng item trên một trang (1 - 100). |
| `status` | String | | Lọc theo trạng thái: `OPEN` hoặc `CLOSED`. |
| `jd_id` | UUID | | Lọc danh sách phiên thuộc một JD cụ thể. |
| `assigned_hr_id`| UUID | | Lọc các phiên do một HR phụ trách. |
| `intake_code` | String | | Tìm chính xác theo mã tiếp nhận hồ sơ. |
| `search` | String | | Tìm kiếm tương đối theo vị trí JD (`role`) hoặc mã `intake_code`. |

#### Response thành công (`200 OK`):
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "e4b5c6d7-e8f9-4a1b-2c3d-4e5f6a7b8c9d",
        "jd_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
        "jd_role": "Backend Developer",
        "hiring_manager_id": "987fcdeb-51a2-43f7-9876-ba0987654321",
        "hiring_manager_name": "Nguyễn Văn HM",
        "assigned_hr_id": "12345678-1234-1234-1234-123456789abc",
        "assigned_hr_name": "Trần Thị HR",
        "department_id": null,
        "intake_code": "be001",
        "headcount": 2,
        "salary_min": "15000000.00",
        "salary_max": "25000000.00",
        "currency": "VND",
        "sla_due_at": "2026-11-30T17:00:00+00:00",
        "application_deadline": "2026-11-20T23:59:59+00:00",
        "status": "OPEN",
        "created_at": "2026-10-30T09:00:00+00:00",
        "updated_at": "2026-10-30T09:00:00+00:00"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

---

### 3.3. Xem chi tiết phiên tuyển dụng

- **Endpoint**: `GET /api/v1/recruitment-sessions/{id}`
- **Quyền hạn**: `HR_MANAGER`, `HR`, `HIRING_MANAGER`.
- **Phân quyền truy cập chi tiết**:
  - `HR_MANAGER`: Xem được chi tiết mọi phiên.
  - `HR`: Xem chi tiết phiên được phân công cho mình.
  - `HIRING_MANAGER`: Xem chi tiết phiên do mình phụ trách hoặc JD do mình tạo.

#### Response thành công (`200 OK`):
```json
{
  "success": true,
  "data": {
    "id": "e4b5c6d7-e8f9-4a1b-2c3d-4e5f6a7b8c9d",
    "status": "OPEN",
    "intake_code": "be001",
    "headcount": 2,
    "salary_min": "15000000.00",
    "salary_max": "25000000.00",
    "currency": "VND",
    "sla_due_at": "2026-11-30T17:00:00+00:00",
    "application_deadline": "2026-11-20T23:59:59+00:00",
    "created_at": "2026-10-30T09:00:00+00:00",
    "updated_at": "2026-10-30T09:00:00+00:00",
    "job_description": {
      "id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
      "role": "Backend Developer",
      "level": "Middle",
      "skills": ["Python", "FastAPI", "PostgreSQL"],
      "work_mode": "HYBRID",
      "work_location": "TP. Hồ Chí Minh",
      "employment_type": "FULL_TIME",
      "status": "APPROVED"
    },
    "hiring_manager": {
      "id": "987fcdeb-51a2-43f7-9876-ba0987654321",
      "fullname": "Nguyễn Văn HM",
      "email": "hm@example.com"
    },
    "assigned_hr": {
      "id": "12345678-1234-1234-1234-123456789abc",
      "fullname": "Trần Thị HR",
      "email": "hr@example.com"
    },
    "department_id": null
  }
}
```

---

### 3.4. Cập nhật thông tin phiên tuyển dụng

- **Endpoint**: `PATCH /api/v1/recruitment-sessions/{id}`
- **Quyền hạn**: Duy nhất `HR_MANAGER`.
- **Mục đích**: Thay đổi phân công HR (`assigned_hr_id`), điều chỉnh hạn nộp hồ sơ, chỉ tiêu tuyển dụng hoặc cập nhật mức lương.

#### Request Body (JSON - chỉ gửi những trường cần cập nhật):
```json
{
  "assigned_hr_id": "87654321-4321-4321-4321-cba987654321",
  "headcount": 3,
  "intake_code": "be001_phase2",
  "salary_min": 18000000,
  "salary_max": 28000000,
  "currency": "VND",
  "application_deadline": "2026-12-15T23:59:59Z",
  "sla_due_at": "2026-12-31T17:00:00Z"
}
```

#### Quy tắc cập nhật:
1. Không cho phép sửa `jd_id` hoặc `hiring_manager_id`.
2. Nếu phiên đang ở trạng thái `CLOSED`, trả lỗi `409 Conflict`.
3. Không nhận các trường ngoài whitelist. Body rỗng trả về `422`.
4. Nếu thay đổi `intake_code`, kiểm tra tính duy nhất toàn hệ thống.

---

### 3.5. Đóng phiên tuyển dụng

- **Endpoint**: `POST /api/v1/recruitment-sessions/{id}/close`
- **Quyền hạn**: Duy nhất `HR_MANAGER`.
- **Mục đích**: Đóng đợt tuyển dụng khi đã tuyển đủ chỉ tiêu hoặc hủy đợt tuyển.

#### Request Body: Không cần body.

#### Xử lý nghiệp vụ:
- Kiểm tra phiên tồn tại. Nếu đang là `CLOSED`, trả về dữ liệu hiện tại (idempotent).
- Chuyển `status` thành `'CLOSED'`, cập nhật `updated_at`.
- Khi phiên đã đóng: Module tiếp nhận Gmail (`/email-cv/sync`) sẽ dừng định tuyến CV vào phiên này.

---

### 3.6. Xóa phiên tuyển dụng

- **Endpoint**: `DELETE /api/v1/recruitment-sessions/{id}`
- **Quyền hạn**: Duy nhất `HR_MANAGER`.
- **Mục đích**: Xóa phiên tạo nhầm khi phiên **chưa phát sinh dữ liệu liên kết**.

#### Xử lý nghiệp vụ:
- Khóa bản ghi phiên trong transaction.
- Kiểm tra ràng buộc tham chiếu: Nếu phiên đã có dữ liệu tham chiếu trong `gmail_cv_imports` (hàng chờ CV tiếp nhận từ Gmail), `gmail_intake_events` hoặc các bảng ứng viên / hồ sơ ứng tuyển, hệ thống từ chối xóa và trả về `409 Conflict`.
- Nếu hoàn toàn chưa có dữ liệu tham chiếu, tiến hành xóa vật lý bản ghi.


### 3.7. Danh sách CV trong phiên (intake)

- **Endpoint**: `GET /api/v1/recruitment-sessions/{identity}/cvs`
- **Quyền hạn**: `require_session_viewer` (`HR_MANAGER`, `HR`, `HIRING_MANAGER` theo quyền phiên).
- **Query**: `status` (lọc trạng thái intake), `search` (tối đa 200 ký tự).

**Response `200`:** `{ "success": true, "data": { "items": [...], "total": N } }`

Mỗi phần tử (`SessionCvListItemDTO`) gồm metadata intake + thông tin CV/rút gọn ứng viên. Trường chấm điểm:

| Trường | Kiểu | Mô tả |
| --- | --- | --- |
| `final_score` | `number \| null` | Điểm rule-based theo JD của phiên. `null` nếu CV chưa `COMPLETED` hoặc scoring thất bại. **Không** có breakdown `score` — dùng `GET /api/v1/cvs/{cv_id}` hoặc `POST /api/v1/cvs/filter` với `expand=full`. |

Logic chấm: [rule scoring.md](../socring/rule%20scoring.md). Hướng dẫn FE: [05-scoring-api.md](../socring/05-scoring-api.md).

> **Lưu ý:** Endpoint này liệt kê CV gắn `gmail_cv_imports` với phiên (email + upload tay đã ghi intake). Danh sách CV đầy đủ theo phiên (mọi nguồn) dùng `POST /api/v1/cvs/filter` với `recruitment_session_id`.

---

## Cập nhật email và PDF theo phiên — 03/11/2026

POST tạo phiên không gửi mã thủ công; BE tự sinh mã và trả thêm `application_email` trong các phản hồi phiên. PATCH không đổi mã/email. GET `/{identity}/jd/pdf` xuất JD đăng tuyển cho phiên còn nhận hồ sơ, áp dụng quyền xem phiên hiện có. Xem [đặc tả chi tiết](application-email.md).
