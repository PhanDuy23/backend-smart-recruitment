# API HR Manager — nhận, hoàn thiện và phê duyệt JD

Prefix `/api/v1/hr-manager/jds`, Bearer JWT với role `hr_manager`. Admin/HM/HR/Interviewer không có quyền dùng các API này (Admin chỉ quản lý tài khoản, không can thiệp nghiệp vụ tuyển dụng). HR Manager xem chung JD trong doanh nghiệp.

| Method | Endpoint | Chức năng |
| --- | --- | --- |
| GET | /api/v1/hr-manager/jds | Danh sách JD HM đã gửi |
| GET | /api/v1/hr-manager/jds/{id} | Chi tiết JD |
| PATCH | /api/v1/hr-manager/jds/{id}/recruitment-info | Lưu thông tin bổ sung |
| POST | /api/v1/hr-manager/jds/{id}/complete | Xác nhận hoàn thiện |
| POST | /api/v1/hr-manager/jds/{id}/approve | Phê duyệt JD (`COMPLETED` → `APPROVED`) |
| POST | /api/v1/hr-manager/jds/{id}/reject | Từ chối JD (`COMPLETED` → `REJECTED`) |
| POST | /api/v1/hr-manager/jds/{id}/request-changes | Yêu cầu sửa JD (`COMPLETED` → `REQUESTED_CHANGES`) |
| GET | /api/v1/hr-manager/jds/{id}/history | Lịch sử xử lý và phê duyệt |
| GET | /api/v1/hr-manager/jds/{id}/pdf | Xuất file PDF JD |

## 1. Danh sách và chi tiết

Danh sách nhận:
- `page` >= 1 (mặc định 1).
- `page_size` 1–100 (mặc định 20).
- `status`: Lọc theo trạng thái `PENDING_COMPLETION`, `COMPLETED`, `APPROVED`, `REJECTED`, `REQUESTED_CHANGES` (bỏ trống để xem tất cả JD đã gửi). Ẩn các bản nháp `DRAFT`.
- `search`: Tối đa 200 ký tự, tìm literal không phân biệt hoa thường trong vị trí (`role`) hoặc mô tả (`description`).

Thứ tự sắp xếp: `updated_at` giảm dần + `id`. Response: `{ "success": true, "data": { "items": [...], "total": 1, "page": 1, "page_size": 20 } }`.

Chi tiết trả `{ "success": true, "data": { ...JD... } }`, gồm thông tin chuyên môn và thông tin tuyển dụng bổ sung. JD nháp `DRAFT` hoặc không tồn tại trả `404 Not Found`. UUID sai định dạng trả `422`.

## 2. Lưu thông tin bổ sung

```json
{
  "benefits": "Bảo hiểm, nghỉ phép và đào tạo theo chính sách công ty.",
  "employment_type": "FULL_TIME",
  "work_mode": "HYBRID",
  "work_location": "TP. Hồ Chí Minh",
  "contact_email": "recruitment@example.com",
  "contact_phone": "+84 901 234 567",
  "application_instructions": "Gửi CV qua email, ghi tên vị trí trong tiêu đề."
}
```

- Chỉ ghi 7 trường trên, không sửa chuyên môn HM, created_by hoặc status. Trường ngoài whitelist/body rỗng trả `422`.
- Chỉ sửa khi `PENDING_COMPLETION`. Lưu từng phần giữ nguyên trạng thái; NULL/chuỗi rỗng xóa giá trị bổ sung để tiếp tục soạn.
- benefits tối đa 20000 ký tự, địa điểm 2000, hướng dẫn 10000, email 255 và đúng định dạng. Điện thoại tối đa 30 ký tự, có 7–15 chữ số, cho phép + đầu chuỗi, khoảng trắng, (), dấu chấm/gạch ngang.
- `employment_type`: `FULL_TIME`/`PART_TIME`/`INTERNSHIP`/`CONTRACT`/`FREELANCE`. `work_mode`: `ONSITE`/`HYBRID`/`REMOTE`.
- Khóa JD và lưu thông tin/audit trong cùng transaction. Chỉ đổi updated_at và ghi `RECRUITMENT_INFO_UPDATED` nếu có thay đổi thực tế; gửi lại y nguyên không thêm lịch sử.
- reason của event cập nhật lưu JSON `{ "changes": { "field": { "before": null, "after": "value" } } }`. History trả thêm changes đã parse.

## 3. Xác nhận hoàn thiện

- `POST /api/v1/hr-manager/jds/{id}/complete`
- Không cần body, kiểm tra dữ liệu đã lưu. Bắt buộc chuyên môn HM đầy đủ, benefits, employment_type, work_mode, contact_email, application_instructions. Địa điểm bắt buộc với ONSITE/HYBRID, tùy chọn với REMOTE. Điện thoại tùy chọn, nếu có phải hợp lệ. Thiếu/sai dữ liệu trả `422`, giữ trạng thái cũ.
- Đủ thông tin: `PENDING_COMPLETION` → `COMPLETED`, ghi một event `COMPLETED` với người/thời điểm; khóa chỉnh sửa. Gọi complete lặp khi `COMPLETED` trả JD hiện tại (idempotent), không thêm event. PATCH sau hoàn thiện trả `409`.

## 4. Phê duyệt JD

- `POST /api/v1/hr-manager/jds/{id}/approve`
- Quyền: Duy nhất `hr_manager` (Bearer JWT).
- Body (tùy chọn):
  ```json
  {
    "reason": "JD đầy đủ thông tin, thông qua để mở phiên tuyển dụng."
  }
  ```
- **Xử lý nghiệp vụ**:
  - Chỉ cho phép duyệt JD khi đang ở trạng thái `COMPLETED`. Nếu JD đang `DRAFT` hay `PENDING_COMPLETION`, trả về lỗi `409 Conflict`.
  - Nếu gọi approve khi JD đã là `APPROVED`, trả về dữ liệu hiện tại (idempotent), không ghi thêm lịch sử.
  - Chuyển `jd.status = 'APPROVED'`, cập nhật `updated_at`.
  - Ghi một bản ghi vào `jd_approval_events` với `action = 'APPROVED'`, `actor_id = current_user.id`, `reason`.
  - Sau khi `APPROVED`, JD sẵn sàng để mở các phiên tuyển dụng (`recruitment_sessions`).

## 5. Từ chối JD

- `POST /api/v1/hr-manager/jds/{id}/reject`
- Quyền: Duy nhất `hr_manager` (Bearer JWT).
- Body (bắt buộc `reason`):
  ```json
  {
    "reason": "Vị trí này tạm thời ngưng tuyển dụng trong quý này."
  }
  ```
- **Xử lý nghiệp vụ**:
  - Bắt buộc có trường `reason` (chuỗi ký tự từ 1–2000 ký tự, không được chỉ chứa khoảng trắng). Thiếu `reason` trả `422 Unprocessable Entity`.
  - Chỉ được từ chối JD ở trạng thái `COMPLETED` hoặc `PENDING_COMPLETION`. JD nháp `DRAFT` trả `409 Conflict`.
  - Chuyển `jd.status = 'REJECTED'`, cập nhật `updated_at`.
  - Ghi một bản ghi vào `jd_approval_events` với `action = 'REJECTED'`, `actor_id = current_user.id`, `reason`.

## 6. Yêu cầu chỉnh sửa lại (Request Changes)

- `POST /api/v1/hr-manager/jds/{id}/request-changes`
- Quyền: Duy nhất `hr_manager` (Bearer JWT).
- Body (bắt buộc `reason`):
  ```json
  {
    "reason": "Cần làm rõ lại các yêu cầu về công nghệ FastAPI và kinh nghiệm tối thiểu."
  }
  ```
- **Xử lý nghiệp vụ**:
  - Bắt buộc có trường `reason` (tối đa 2000 ký tự, không được để trống). Thiếu trả `422`.
  - Chỉ áp dụng cho JD ở trạng thái `COMPLETED` hoặc `PENDING_COMPLETION`.
  - Chuyển `jd.status = 'REQUESTED_CHANGES'`, cập nhật `updated_at`.
  - Ghi một bản ghi vào `jd_approval_events` với `action = 'REQUESTED_CHANGES'`, `actor_id = current_user.id`, `reason`.
  - HM sẽ nhận được trạng thái này để chỉnh sửa lại thông tin chuyên môn và gửi lại (`submit`).

## 7. Lịch sử xử lý và phê duyệt

- `GET /api/v1/hr-manager/jds/{id}/history`
- Nhận `page`/`page_size` như danh sách. Response `items`/`total`/`page`/`page_size`.
- Mỗi item gồm: `id`, `jd_id`, `actor_id`, `actor_name`, `action`, `reason`, `changes`, `created_at`; sắp xếp thời gian giảm dần và `id`.
- Bao gồm đầy đủ các sự kiện: `SUBMITTED`, `RECRUITMENT_INFO_UPDATED`, `COMPLETED`, `APPROVED`, `REJECTED`, `REQUESTED_CHANGES`. Không sửa/xóa lịch sử.

## Tóm tắt phiên của các JD

GET /api/v1/hr-manager/jds/session-summaries?jd_ids=<uuid>&jd_ids=<uuid> — chỉ HR Manager, Bearer token như các endpoint JD hiện có. Bắt buộc 1–100 UUID; sai định dạng/quá giới hạn trả 422.

Response success=true, data là mảng {jd_id, total, session}. total đếm tất cả phiên của JD; session ưu tiên OPEN, không có OPEN thì lấy mới nhất theo created_at DESC, id DESC. Chưa có phiên: total=0, session=null. session gồm id, status, intake_code, assigned_hr_id, assigned_hr_name, assigned_hr_email và application_deadline. Gộp các JD trong một query để dùng trên trang danh sách.

Không thêm bảng/cột DB. API mở phiên trả 409 nếu JD đã có phiên OPEN; phải đóng phiên trước khi tạo đợt mới. Kiểm tra này dùng khóa JD trong transaction, không thay đổi constraint DB.