# API HR Manager — JD v2

Prefix `/api/v1/hr-manager/jds`.  
Auth: Bearer JWT, role `hr_manager`. Các role khác nhận 403.  
HR Manager thấy tất cả JD đã được HM gửi (không phân biệt người tạo).

| Method | Path | Chức năng | Status |
|---|---|---|---|
| `GET` | `/hr-manager/jds` | Danh sách JD đã gửi | 200 |
| `GET` | `/hr-manager/jds/session-summaries` | Tóm tắt phiên tuyển dụng theo JD | 200 |
| `GET` | `/hr-manager/jds/{id}` | Chi tiết JD | 200 |
| `PATCH` | `/hr-manager/jds/{id}/recruitment-info` | Bổ sung thông tin liên lạc & phúc lợi | 200 |
| `PATCH` | `/hr-manager/jds/{id}/status` | Chuyển trạng thái JD | 200 |
| `GET` | `/hr-manager/jds/{id}/history` | Lịch sử duyệt | 200 |
| `GET` | `/hr-manager/jds/{id}/pdf` | Xuất PDF JD | 200 |

---

## GET /session-summaries — Tóm tắt phiên tuyển dụng

Trả tóm tắt phiên tuyển dụng cho danh sách JD. Dùng trên trang danh sách JD để hiển thị trạng thái phiên mà không cần N+1 query.

**Query params:**

| Param | Mô tả |
|---|---|
| `jd_ids` | Danh sách UUID, 1–100 phần tử. Truyền nhiều lần: `?jd_ids=uuid1&jd_ids=uuid2` |

**Response:**
```json
{
  "success": true,
  "data": [
    {
      "jd_id": "uuid",
      "total": 2,
      "session": {
        "id": "uuid",
        "status": "OPEN",
        "intake_code": "backend-2026-q4",
        "assigned_hr_id": "uuid | null",
        "assigned_hr_name": "Nguyen Van A | null",
        "assigned_hr_email": "hr@company.com | null",
        "application_deadline": "2026-12-31T00:00:00Z | null"
      }
    },
    {
      "jd_id": "uuid-2",
      "total": 0,
      "session": null
    }
  ]
}
```

- `total`: tổng số phiên của JD (kể cả đã đóng).
- `session`: phiên đại diện — ưu tiên phiên `OPEN`, nếu không có thì lấy phiên mới nhất theo `created_at DESC`. `null` nếu chưa có phiên nào.
- Thứ tự response giữ nguyên theo thứ tự `jd_ids` gửi lên.
- UUID không tồn tại hoặc không có phiên → `total: 0, session: null` (không trả 404).

---

## GET / — Danh sách JD

Chỉ hiển thị JD đang ở: `PENDING_COMPLETION`, `COMPLETED`, `APPROVED`, `REJECTED`, `REQUESTED_CHANGES`. Ẩn `DRAFT`.

**Query params:**

| Param | Mặc định | Mô tả |
|---|---|---|
| `page` | 1 | ≥ 1 |
| `page_size` | 20 | 1–100 |
| `status` | (tất cả visible) | `PENDING_COMPLETION` \| `COMPLETED` \| `APPROVED` \| `REJECTED` \| `REQUESTED_CHANGES` |
| `search` | `""` | Tìm trong `role` và `description`, tối đa 200 ký tự |

Sắp xếp `updated_at DESC`.

---

## GET /{id} — Chi tiết

JD ở `DRAFT` hoặc không tồn tại → 404.

---

## PATCH /{id}/recruitment-info — Bổ sung thông tin tuyển dụng

HR điền thông tin mà HM không có quyền sửa. Chỉ ghi trường có mặt trong body.

**Chỉ áp dụng khi JD đang `PENDING_COMPLETION`.** Trạng thái khác → 409.

**Request body:**
```json
{
  "benefits": "Thưởng tháng 13, bảo hiểm sức khỏe, làm việc hybrid linh hoạt.",
  "contact_email": "recruitment@company.com",
  "contact_phone": "+84 901 234 567",
  "application_instructions": "Gửi CV qua hệ thống, ghi rõ vị trí ứng tuyển."
}
```

**Quy tắc:**
- `benefits` tối đa 20.000 ký tự.
- `contact_email` tối đa 255 ký tự.
- `contact_phone` tối đa 30 ký tự, có 7–15 chữ số, cho phép `+`, khoảng trắng, `()`, dấu `.` / `-`.
- `application_instructions` tối đa 10.000 ký tự.
- Body rỗng → 422.
- Chỉ ghi trường thay đổi thực sự, không ghi event nếu không có thay đổi.
- Ghi audit event `RECRUITMENT_INFO_UPDATED` với `reason` = JSON `{ "changes": { "field": { "before": ..., "after": ... } } }`.

---

## PATCH /{id}/status — Chuyển trạng thái

Gộp 3 endpoint cũ (`complete`, `approve`, `reject`, `request-changes`) thành 1.

**Request body:**
```json
{
  "status": "COMPLETED | APPROVED | REJECTED | REQUESTED_CHANGES",
  "reason": "Lý do (bắt buộc với REJECTED và REQUESTED_CHANGES)"
}
```

### Bảng transition hợp lệ

| `status` gửi lên | Trạng thái hiện tại hợp lệ | `reason` |
|---|---|---|
| `COMPLETED` | `PENDING_COMPLETION` | Tùy chọn |
| `APPROVED` | `COMPLETED` | Tùy chọn |
| `REJECTED` | `PENDING_COMPLETION`, `COMPLETED` | **Bắt buộc** |
| `REQUESTED_CHANGES` | `PENDING_COMPLETION`, `COMPLETED` | **Bắt buộc** |

**Quy tắc:**
- Transition không hợp lệ → 409 kèm message rõ trạng thái hiện tại và trạng thái cho phép.
- `REJECTED` / `REQUESTED_CHANGES` không có `reason` hoặc `reason` trống → 422.
- `reason` tối đa 2.000 ký tự.
- Idempotent: nếu JD đã ở đúng trạng thái đích rồi, trả về JD hiện tại, không ghi thêm event.

**Validate khi chuyển sang `COMPLETED`:**  
Trước khi cho phép, kiểm tra JD đủ thông tin:

| Trường | Bắt buộc |
|---|---|
| `role` | ✓ |
| `level` | ✓ |
| `description` | ✓ |
| `benefits` | ✓ |
| `employment_type` | ✓ |
| `work_mode` | ✓ |
| `contact_email` | ✓ |
| `application_instructions` | ✓ |
| `must_have_skills` | ✓ ít nhất 1 skill |
| `work_location` | ✓ nếu `work_mode` là `ONSITE` hoặc `HYBRID` |

Thiếu bất kỳ trường nào → 422 kèm danh sách trường còn thiếu.

**Sau khi chuyển trạng thái:**
- Cập nhật `jd.status`, `jd.reason`, `jd.updated_at`.
- Ghi audit event với `action` tương ứng (`COMPLETED` / `APPROVED` / `REJECTED` / `REQUESTED_CHANGES`).
- Gửi notification.

---

## GET /{id}/history — Lịch sử duyệt

**Query params:** `page` (mặc định 1), `page_size` (mặc định 20, tối đa 100).

Sắp xếp `created_at DESC`.

**Response item:**
```json
{
  "id": "uuid",
  "jd_id": "uuid",
  "actor_id": "uuid",
  "actor_name": "Nguyen Van A",
  "action": "SUBMITTED | RECRUITMENT_INFO_UPDATED | COMPLETED | APPROVED | REJECTED | REQUESTED_CHANGES",
  "reason": "string | null",
  "changes": {
    "contact_email": { "before": null, "after": "hr@company.com" }
  },
  "created_at": "2026-11-29T08:00:00Z"
}
```

`changes` chỉ có giá trị với event `RECRUITMENT_INFO_UPDATED`, null với các event khác.

---

## Error codes

| Code | Nguyên nhân |
|---|---|
| 401 | Chưa đăng nhập |
| 403 | Sai role |
| 404 | JD không tồn tại hoặc đang ở DRAFT |
| 409 | Sai trạng thái / transition không hợp lệ |
| 422 | Dữ liệu không hợp lệ hoặc JD thiếu thông tin để COMPLETE |
