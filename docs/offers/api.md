# API Offer (Quản lý Offer ứng viên)

Tài liệu đặc tả API module `offers` — quản lý offer cho từng CV trong phiên tuyển dụng.

- **Base path prefix**: `/api/v1/offers`
- **Xác thực**: Bearer JWT trên header `Authorization: Bearer <token>`.
- **Phân quyền**:
  - Đọc (list, metrics, detail): `HR_MANAGER`, `HR`, `HIRING_MANAGER` (`require_session_viewer`). `HR` chỉ thấy offer của phiên được phân công cho mình; `HIRING_MANAGER` chỉ thấy phiên mình phụ trách.
  - Ghi (tạo, cập nhật, chuyển trạng thái): `HR`, `HR_MANAGER` (`require_hr`). `HR` phải là người phụ trách phiên.

---

## 1. Cấu trúc bảng dữ liệu `offers`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Diễn giải |
| --- | --- | --- | --- |
| `id` | UUID | PK, DEFAULT `gen_random_uuid()` | Khóa chính của Offer |
| `cv_id` | UUID | FK → `cvs.id`, NOT NULL, **UNIQUE** | Mỗi CV chỉ có 1 offer duy nhất |
| `candidate_id` | UUID | FK → `candidates.id`, NOT NULL | Ứng viên nhận offer |
| `recruitment_session_id` | UUID | FK → `recruitment_sessions.id`, NOT NULL | Phiên tuyển dụng tương ứng |
| `status` | VARCHAR(30) | NOT NULL, DEFAULT `PENDING_OFFER` | `PENDING_OFFER`, `OFFER_SET`, `OFFER_SENT`, `ACCEPTED`, `REJECTED`, `CANCELLED` (check `offer_status`) |
| `salary_amount` | VARCHAR(100) | NULL | Mức thu nhập thỏa thuận (VD: `"25,000,000 VND"`) |
| `salary_numeric` | NUMERIC(15, 2) | NULL, >= 0 | Giá trị số phục vụ thống kê |
| `salary_currency` | VARCHAR(10) | NOT NULL, DEFAULT `'VND'` | Đơn vị tiền tệ |
| `start_date` | DATE | NULL | Ngày dự kiến bắt đầu làm việc |
| `deadline` | DATE | NULL | Hạn chót ứng viên phản hồi |
| `work_location` | VARCHAR(255) | NULL | Địa điểm làm việc |
| `contract_type` | VARCHAR(50) | NULL | Loại hợp đồng (Thử việc, Chính thức, Thời vụ) |
| `probation_period` | VARCHAR(50) | NULL | Thời gian/chế độ thử việc |
| `note` | TEXT | NULL | Ghi chú nội bộ của HR |
| `rejection_reason` | TEXT | NULL | Lý do từ chối (bắt buộc khi `status = REJECTED`) |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT `now()` | Thời điểm tạo |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT `now()` | Thời điểm cập nhật cuối |

**Index**:
- `uq_offers_cv_id`: unique trên `cv_id`.
- `idx_offers_session_status`: composite trên `(recruitment_session_id, status)` — phục vụ lọc danh sách và đếm metrics theo phiên.
- `ix_offers_status`: index trên `status`.

**Thay đổi kèm theo** (migration `k01_offers`):
- Thêm giá trị `hired` vào enum `cvstatus` — set cho `cvs.status` khi offer được `ACCEPTED`.
- Thêm cột `recruitment_sessions.hired_count INT NOT NULL DEFAULT 0` — tăng khi offer được `ACCEPTED`.

## 2. Sơ đồ chuyển trạng thái

```
PENDING_OFFER ──► OFFER_SET ──► OFFER_SENT ──► ACCEPTED
     │                │              │
     └────────────────┴──► CANCELLED └──► REJECTED (bắt buộc rejection_reason)
```

- `PENDING_OFFER → OFFER_SET`: tự động khi HR PUT thông tin offer (hoặc POST tạo mới set luôn `OFFER_SET`).
- `OFFER_SET → OFFER_SENT`: khi HR đã gửi offer cho ứng viên (qua Gmail service, ngoài phạm vi API này).
- `OFFER_SENT → ACCEPTED`: transaction set `cvs.status = 'hired'` và `recruitment_sessions.hired_count += 1`.
- `OFFER_SENT → REJECTED`: bắt buộc `rejection_reason`.
- Trạng thái kết thúc (`ACCEPTED`, `REJECTED`, `CANCELLED`): không chuyển tiếp, không sửa thông tin.

## 3. Bảng tổng hợp API

| Method | Endpoint | Quyền | Chức năng |
| --- | --- | --- | --- |
| `GET` | `/api/v1/offers` | HR_MANAGER, HR, HIRING_MANAGER | Danh sách offer theo phiên, lọc trạng thái, tìm kiếm, phân trang |
| `GET` | `/api/v1/offers/metrics` | HR_MANAGER, HR, HIRING_MANAGER | Số lượng offer theo từng trạng thái theo phiên |
| `GET` | `/api/v1/offers/by-cv/{cv_id}` | HR_MANAGER, HR, HIRING_MANAGER | Chi tiết offer của một CV |
| `GET` | `/api/v1/offers/{offer_id}` | HR_MANAGER, HR, HIRING_MANAGER | Chi tiết một offer |
| `POST` | `/api/v1/offers` | HR, HR_MANAGER | Tạo/thiết lập offer cho `cv_id` |
| `PUT` | `/api/v1/offers/{offer_id}` | HR, HR_MANAGER | Cập nhật lương, ngày, địa điểm, hợp đồng, ghi chú |
| `PATCH` | `/api/v1/offers/{offer_id}/status` | HR, HR_MANAGER | Chuyển trạng thái offer |

## 4. Chi tiết từng API

### 4.1. GET /api/v1/offers — Danh sách offer

**Query parameters**:

| Tham số | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `session_id` | UUID | Có | ID phiên tuyển dụng |
| `status` | String | Không | Lọc theo trạng thái |
| `search` | String | Không | Tìm theo tên/email/SĐT ứng viên (ilike) |
| `page` | Integer | Không (mặc định 1) | Số trang, >= 1 |
| `page_size` | Integer | Không (mặc định 20) | 1–100 |

**Response `200`**:
```json
{
  "success": true,
  "data": [
    {
      "id": "b9d0e1f2-3a4b-5c6d-7e8f-9a0b1c2d3e4f",
      "cv_id": "1a2b3c4d-...",
      "candidate_id": "5e6f7a8b-...",
      "recruitment_session_id": "9c0d1e2f-...",
      "status": "OFFER_SET",
      "salary_amount": "25,000,000 VND",
      "salary_numeric": "25000000.00",
      "salary_currency": "VND",
      "start_date": "2026-12-15",
      "deadline": "2026-12-10",
      "work_location": "Hà Nội",
      "contract_type": "Chính thức",
      "probation_period": "2 tháng, 85% lương",
      "note": "Ứng viên tốt, duyệt nhanh",
      "rejection_reason": null,
      "created_at": "2026-12-03T09:00:00+00:00",
      "updated_at": "2026-12-03T09:00:00+00:00",
      "candidate": {
        "id": "5e6f7a8b-...",
        "full_name": "Nguyễn Văn A",
        "email": "a@example.com",
        "phone_number": "0901234567"
      }
    }
  ],
  "pagination": { "total": 12, "page": 1, "page_size": 20, "skip": 0 }
}
```

### 4.2. GET /api/v1/offers/metrics — Thống kê theo trạng thái

**Query**: `session_id` (bắt buộc).

**Response `200`**:
```json
{
  "success": true,
  "data": {
    "session_id": "9c0d1e2f-...",
    "total": 12,
    "pending": 0,
    "set": 5,
    "sent": 3,
    "accepted": 2,
    "rejected": 1,
    "cancelled": 1
  }
}
```

### 4.3. GET /api/v1/offers/by-cv/{cv_id}

Trả về chi tiết offer của CV. Lỗi `404` nếu CV chưa có offer.

### 4.4. GET /api/v1/offers/{offer_id}

Trả về chi tiết một offer. Lỗi `404` nếu không tồn tại hoặc không có quyền.

### 4.5. POST /api/v1/offers — Tạo offer

**Request body**:
```json
{
  "cv_id": "1a2b3c4d-...",
  "salary_amount": "25,000,000 VND",
  "salary_numeric": 25000000,
  "salary_currency": "VND",
  "start_date": "2026-12-15",
  "deadline": "2026-12-10",
  "work_location": "Hà Nội",
  "contract_type": "Chính thức",
  "probation_period": "2 tháng, 85% lương",
  "note": "Ghi chú nội bộ"
}
```

**Logic**:
1. `cv_id` phải tồn tại, CV và ứng viên chưa bị xóa (`deleted_at IS NULL`), nếu không `404`.
2. Backend tự suy `candidate_id` và `recruitment_session_id` từ bản ghi CV.
3. Phiên phải đang `OPEN`, nếu không `409`.
4. CV chưa có offer (unique `cv_id`), nếu không `409`.
5. Tạo bản ghi với `status = 'OFFER_SET'`.

**Response `201`**: offer đầy đủ thông tin (như item ở 4.1).

### 4.6. PUT /api/v1/offers/{offer_id} — Cập nhật offer

Body tương tự POST nhưng **không có `cv_id`**; mọi trường đều tùy chọn (giá trị null sẽ xóa trường đó).

**Logic**:
- Chỉ cho phép khi offer chưa kết thúc (`PENDING_OFFER`/`OFFER_SET`/`OFFER_SENT`); đã `ACCEPTED`/`REJECTED`/`CANCELLED` → `409`.
- Nếu đang `PENDING_OFFER` thì tự chuyển thành `OFFER_SET`.

### 4.7. PATCH /api/v1/offers/{offer_id}/status — Chuyển trạng thái

**Request body**:
```json
{ "status": "REJECTED", "rejection_reason": "Ứng viên nhận việc ở công ty khác" }
```

**Logic theo trạng thái**:
- `OFFER_SENT`: HR đã gửi offer cho ứng viên (email gửi qua Gmail service, ngoài scope API này — chỉ đánh dấu trạng thái).
- `ACCEPTED` (chỉ từ `OFFER_SENT`): transaction set `cvs.status = 'hired'` và `recruitment_sessions.hired_count += 1`.
- `REJECTED` (chỉ từ `OFFER_SENT`): bắt buộc `rejection_reason` không rỗng, nếu không `422`.
- `CANCELLED` (từ mọi trạng thái chưa kết thúc).
- Chuyển không hợp lệ → `409`.

**Response `200`**: offer sau khi cập nhật.

## 5. Bảng lỗi

| HTTP | Điều kiện |
| --- | --- |
| `401` | Thiếu/không hợp lệ token |
| `403` | Vai trò không được phép (ghi ngoài HR/HR_MANAGER) |
| `404` | Không tìm thấy offer/CV/phiên, hoặc phiên không thuộc quyền truy cập |
| `409` | CV đã có offer; phiên đã đóng; offer đã kết thúc; chuyển trạng thái không hợp lệ |
| `422` | Thiếu `rejection_reason` khi REJECTED; validation body thất bại |

## 6. Ghi chú kỹ thuật

- **Email offer**: gửi qua Gmail service của module `email_cv`; có thể enqueue vào `candidate_emails` với `kind = 'OFFER_LETTER'` (bảng hiện có đã hỗ trợ `cv_id`, `session_id`, `idempotency_key`). API này chỉ đánh dấu `status = OFFER_SENT`.
- **`hired_count`**: cột denormalized trên `recruitment_sessions`, chỉ tăng khi `ACCEPTED`; không giảm khi revoke (offer đã kết thúc không chuyển lại).
