# API Lịch rảnh (Availability Schedules)

Tài liệu đặc tả API quản lý **bộ lịch rảnh** của HR / Interviewer / Hiring Manager: mỗi user có thể tạo nhiều bộ lịch có tên; mỗi bộ chứa nhiều **khung giờ** (`slot_date` + `start_time` + `end_time`).

- **Base path**: `/api/v1/availability-schedules`
- **Xác thực**: Bearer JWT — `Authorization: Bearer <access_token>`
- **Phân quyền**: `require_availability_editor` — các role `admin`, `hr_manager`, `hr`, `hiring_manager`, `technical_interviewer`. Mọi thao tác list / get / update / delete chỉ áp dụng trên **lịch do chính user đăng nhập tạo** (`user_id = actor.id`).

ORM: `src/modules/availability/models.py`. Migration: `user_availability_schedules`, `user_availability_slots` (FK slot → schedule `ON DELETE CASCADE`).

---

## 1. Cấu trúc dữ liệu

### 1.1. `user_availability_schedules`

| Cột | Kiểu | Ghi chú |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK → `users.id`, RESTRICT |
| `recruitment_session_id` | UUID, NULL | FK → `recruitment_sessions.id`, SET NULL khi xóa phiên |
| `name` | VARCHAR(255) | Tên bộ lịch (vd. *Lịch rảnh tuần 3*) |
| `description` | TEXT, NULL | Ghi chú |
| `timezone` | VARCHAR(64) | Mặc định `Asia/Ho_Chi_Minh` |
| `status` | VARCHAR(20) | `active` \| `archived` |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

### 1.2. `user_availability_slots`

| Cột | Kiểu | Ghi chú |
| --- | --- | --- |
| `id` | UUID | PK |
| `schedule_id` | UUID | FK → `user_availability_schedules.id`, CASCADE |
| `slot_date` | DATE | Ngày (theo timezone của bộ lịch) |
| `start_time`, `end_time` | TIME | `start_time < end_time` (CHECK) |

---

## 2. Bảng tổng hợp API

| Method | Endpoint | Mã HTTP | Chức năng |
| --- | --- | --- | --- |
| `POST` | `/api/v1/availability-schedules` | 201 | Tạo bộ lịch (có thể kèm danh sách khung giờ ban đầu) |
| `GET` | `/api/v1/availability-schedules` | 200 | Danh sách bộ lịch của user đăng nhập (phân trang) |
| `GET` | `/api/v1/availability-schedules/by-recruitment-session/{recruitment_session_id}` | 200 | Chi tiết các bộ lịch gắn với một phiên tuyển dụng (mọi user), kèm khung giờ |
| `GET` | `/api/v1/availability-schedules/{schedule_id}` | 200 | Chi tiết một bộ lịch của chính user (kèm khung giờ) |
| `PATCH` | `/api/v1/availability-schedules/{schedule_id}` | 200 | Cập nhật metadata và/hoặc đồng bộ khung giờ |
| `DELETE` | `/api/v1/availability-schedules/{schedule_id}` | 200 | Xóa bộ lịch (xóa luôn mọi khung giờ con) |

---

## 3. Chi tiết từng API

### 3.1. Tạo bộ lịch — `POST /api/v1/availability-schedules`

#### Request body

```json
{
  "name": "Lịch rảnh phỏng vấn intern 15/1",
  "description": "Tuần phỏng vấn thực tập",
  "timezone": "Asia/Ho_Chi_Minh",
  "recruitment_session_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
  "slots": [
    {
      "slot_date": "2026-01-15",
      "start_time": "09:00:00",
      "end_time": "11:30:00"
    }
  ]
}
```

| Field | Bắt buộc | Ghi chú |
| --- | --- | --- |
| `name` | Có | 1–255 ký tự |
| `description` | Không | Tối đa 5000 ký tự |
| `timezone` | Không | Mặc định `Asia/Ho_Chi_Minh` |
| `recruitment_session_id` | Không | Nếu có: phiên phải tồn tại và actor có quyền (HR chỉ phiên được gán; HM chỉ phiên liên quan JD của mình) |
| `slots` | Không | Mặc định `[]`, tối đa 200 khung; mỗi khung: `start_time < end_time` |

#### Response

`DataResponse<AvailabilityScheduleResponse>` — gồm metadata bộ lịch và `slots[]` vừa tạo. `status` luôn `active`.

---

### 3.2. Danh sách bộ lịch — `GET /api/v1/availability-schedules`

#### Query

| Param | Mặc định | Ghi chú |
| --- | --- | --- |
| `page` | `1` | ≥ 1 |
| `page_size` | `20` | 1–100 |
| `status` | (không lọc) | `active` hoặc `archived` |

#### Response

`PaginatedResponse<AvailabilityScheduleListItem>` — **không** có `slots`. Sắp xếp `created_at` giảm dần.

---

### 3.3. Chi tiết bộ lịch theo phiên tuyển dụng — `GET /api/v1/availability-schedules/by-recruitment-session/{recruitment_session_id}`

Lấy **tất cả** bộ lịch rảnh có `recruitment_session_id` trùng với phiên (của mọi user đã gắn lịch vào phiên), mỗi bộ kèm đầy đủ `slots`.

#### Query

| Param | Ghi chú |
| --- | --- |
| `status` | Tùy chọn: `active` \| `archived` — không gửi thì lấy mọi trạng thái |

#### Phân quyền xem phiên

Giống quy tắc khi gắn `recruitment_session_id` lúc tạo/cập nhật lịch:

- `HR`: chỉ phiên `assigned_hr_id` = mình.
- `HIRING_MANAGER`: phiên do mình là HM hoặc JD do mình tạo.
- `HR_MANAGER`, `ADMIN`, `TECHNICAL_INTERVIEWER`: phiên phải tồn tại.

Không có quyền xem phiên → **404** `Không tìm thấy phiên tuyển dụng.`

#### Response

```json
{
  "success": true,
  "data": {
    "recruitment_session_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
    "schedules": [
      {
        "id": "...",
        "user_id": "...",
        "recruitment_session_id": "c1a2b3c4-...",
        "name": "Lịch rảnh tuần 3",
        "slots": []
      }
    ]
  }
}
```

`schedules` rỗng nếu chưa ai tạo lịch gắn phiên này.

---

### 3.4. Chi tiết bộ lịch của mình — `GET /api/v1/availability-schedules/{schedule_id}`

Trả về `DataResponse<AvailabilityScheduleResponse>` với `slots` sắp theo `slot_date`, `start_time`.

- Không phải chủ sở hữu → **404** `Không tìm thấy lịch rảnh.`

---

### 3.5. Cập nhật bộ lịch — `PATCH /api/v1/availability-schedules/{schedule_id}`

Partial update: **chỉ field có trong body mới thay đổi**. Không gửi field = **giữ nguyên** (không xóa).

#### Metadata

| Field | Không gửi | Gửi giá trị | Gửi `null` |
| --- | --- | --- | --- |
| `name` | Giữ | Đổi tên | 422 (không cho null) |
| `description` | Giữ | Đổi mô tả | Xóa mô tả |
| `timezone` | Giữ | Đổi timezone | 422 |
| `recruitment_session_id` | Giữ | Gắn session (kiểm tra quyền) | Bỏ gắn session |
| `status` | Giữ | `active` / `archived` | 422 |

Body phải có **ít nhất một field**.

#### Đồng bộ khung giờ — field `slots`

| Cách gửi | Hành vi |
| --- | --- |
| Không gửi `slots` | Không thay đổi khung hiện có |
| Gửi `slots: [...]` | **Đồng bộ**: danh sách sau cùng của lịch |

Trong mỗi phần tử `slots`:

- Có **`id`**: cập nhật khung thuộc đúng `schedule_id` (`slot_date`, `start_time`, `end_time`).
- **Không `id`**: thêm khung mới.
- Khung cũ **không** nằm trong list (theo `id`) → **xóa**.
- `slots: []` → xóa **tất cả** khung của lịch.

`id` không thuộc lịch → **404** `Không tìm thấy khung giờ trong lịch này.`

#### Ví dụ

```json
{
  "name": "Lịch rảnh tuần 3 (đã chỉnh)",
  "slots": [
    {
      "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
      "slot_date": "2026-01-15",
      "start_time": "10:00:00",
      "end_time": "11:30:00"
    },
    {
      "slot_date": "2026-01-17",
      "start_time": "14:00:00",
      "end_time": "16:00:00"
    }
  ]
}
```

Response: `DataResponse<AvailabilityScheduleResponse>` đầy đủ `slots`.

---

### 3.6. Xóa bộ lịch — `DELETE /api/v1/availability-schedules/{schedule_id}`

Xóa hẳn bản ghi `user_availability_schedules`; các `user_availability_slots` liên quan bị xóa theo **CASCADE**.

- Chỉ chủ `user_id` mới xóa được; không thuộc user → **404**.

#### Response

```json
{
  "success": true,
  "message": "Đã xóa lịch rảnh."
}
```

---

## 4. Lỗi thường gặp

| HTTP | Ngữ cảnh |
| --- | --- |
| 401 | Thiếu / token không hợp lệ |
| 403 | Role không thuộc `require_availability_editor` |
| 404 | Lịch hoặc khung không tồn tại / không thuộc user; session không tồn tại hoặc không có quyền |
| 422 | Body validation (Pydantic): ví dụ trùng `slot.id`, `start_time >= end_time`, PATCH không có field nào |

---

## 5. Liên kết khác

- Phiên tuyển dụng (gắn tùy chọn vào bộ lịch): [recruitment-sessions/api.md](../recruitment-sessions/api.md)
- Thiết kế DB (tóm tắt bảng lịch rảnh): [database-design.md](../overview/database-design.md)