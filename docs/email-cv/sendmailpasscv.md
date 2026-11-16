# API gửi mail pass CV và thư mời phỏng vấn

Tiền tố: `/api/v1`. Yêu cầu Bearer token. Response thành công: `{ "success": true, "data": ... }`.

## Email ứng viên

**HR:** chỉ thao tác CV thuộc phiên mình phụ trách. **HR Manager:** được xem lịch sử/chi tiết, không soạn hoặc gửi thay HR.

| Method | Endpoint | Chức năng | Quyền / điều kiện | HTTP |
|---|---|---|---|---|
| GET | `/cvs/{cv_id}/emails/interview-invitation/preview` | Lấy mẫu đã điền thông tin; query `template_id` tùy chọn, bỏ qua thì dùng mặc định | HR, phiên OPEN, CV `cv_passed` | 200 |
| POST | `/cvs/{cv_id}/emails/drafts` | Lưu nháp | HR, phiên OPEN | 201 |
| GET | `/cvs/{cv_id}/emails` | Danh sách nháp và lịch sử thư | HR / HR Manager | 200 |
| GET | `/cvs/{cv_id}/emails/{email_id}` | Xem chi tiết thư | HR / HR Manager | 200 |
| PUT | `/cvs/{cv_id}/emails/{email_id}/draft` | Sửa toàn bộ nội dung nháp | HR, OPEN, DRAFT | 200 |
| DELETE | `/cvs/{cv_id}/emails/{email_id}/draft` | Xóa nháp; query bắt buộc `expected_revision` | HR, DRAFT | 200 |
| POST | `/cvs/{cv_id}/emails/{email_id}/send` | Gửi nháp đã lưu | HR, OPEN, CV `cv_passed` | 202 |
| POST | `/cvs/{cv_id}/emails/{email_id}/cancel` | Hủy thư đang chờ | HR, QUEUED | 200 |
| POST | `/cvs/{cv_id}/emails/{email_id}/retry` | Thử gửi lại thư lỗi | HR, OPEN, CV `cv_passed`, FAILED; QUEUED trả bản ghi hiện có | 202 |
| POST | `/cvs/{cv_id}/emails` | Gửi trực tiếp, không qua nháp | HR, OPEN, CV `cv_passed` | 202 |

Danh sách hỗ trợ query `page=1`, `page_size=20` (tối đa 100), `status` tùy chọn. Response: `items`, `total`, `page`, `page_size`.

### Request

| Thao tác | Body |
|---|---|
| Tạo nháp | `{ "idempotency_key": "UUID", "recipient": null, "subject": "", "body": "" }` |
| Sửa nháp | `{ "expected_revision": 1, "recipient": "candidate@example.com", "subject": "Thư mời", "body": "Nội dung" }` |
| Gửi nháp / hủy chờ | `{ "expected_revision": 2 }` |
| Retry | Không cần body |
| Gửi trực tiếp | `{ "idempotency_key": "UUID", "recipient": "candidate@example.com", "subject": "Thư mời", "body": "Nội dung" }` |

- ID và idempotency_key là UUID. Dùng lại cùng key khi thử lại yêu cầu tạo, không sinh key mới sau timeout.
- Nháp được thiếu người nhận/tiêu đề/nội dung; PUT thay toàn bộ, trường bỏ qua về giá trị rỗng. Nháp chưa có người nhận trả `recipient=""`.
- Khi gửi phải đủ dữ liệu, email hợp lệ, không còn biến `{{...}}`. Subject tối đa 200 ký tự, body 20.000, recipient 255.
- Lấy revision từ bản ghi mới nhất để sửa/xóa/gửi/hủy; sai revision trả 409.

### Response chính

| Loại | Trường trong data |
|---|---|
| Preview | cv_id, session_id, template_id, template_name, recipient, subject, body, variables, from_email, reply_to, content_type, warning |
| Bản ghi thư | id, cv_id, session_id, recipient, subject, body, status, revision, mailbox, created_at, updated_at, sent_at, last_error; kèm thông tin kỹ thuật gửi |
| Xóa nháp | id, deleted=true |

### Trạng thái

| Status | Ý nghĩa | Thao tác |
|---|---|---|
| DRAFT | Nháp | Sửa, xóa, gửi |
| QUEUED | Chờ gửi | Hủy |
| SENDING | Worker đang xử lý | Chỉ xem |
| SENT | Đã gửi thành công | Chỉ xem |
| FAILED | Gửi lỗi xác định | Retry |
| UNKNOWN | Chưa xác định kết quả | Chỉ xem, kiểm tra Gmail Sent; không tự retry |
| CANCELLED | Đã hủy | Chỉ xem; được tạo nháp mới |

HTTP 202 là vào hàng đợi, chưa phải gửi thành công. Một CV chỉ có một thư mời chưa CANCELLED. Không sửa/xóa thư đã yêu cầu gửi. Xóa nháp và hủy chờ không bắt buộc phiên còn OPEN hoặc CV còn pass.

## Mẫu email

| Method | Endpoint | Chức năng | Quyền | HTTP |
|---|---|---|---|---|
| GET | `/email-templates/variables` | Danh mục biến `{key, label, placeholder}` | HR / HR Manager | 200 |
| GET | `/email-templates` | Danh sách mẫu hoạt động | HR / HR Manager | 200 |
| GET | `/email-templates?include_inactive=true` | Gồm mẫu ngừng dùng | HR Manager | 200 |
| POST | `/email-templates` | Tạo mẫu | HR Manager | 201 |
| PUT | `/email-templates/{template_id}` | Sửa mẫu / ngừng dùng | HR Manager | 200 |
| POST | `/email-templates/{template_id}/default` | Đặt mặc định | HR Manager | 200 |

POST/PUT:

```json
{
  "name": "Thư mời phỏng vấn",
  "kind": "INTERVIEW_INVITATION",
  "subject": "[{{company_name}}] Thư mời — {{position}}",
  "body": "Chào {{candidate_name}},\nLịch: {{interview_schedule}}\nHình thức: {{interview_mode}}\nĐịa điểm/Link: {{interview_location}}\n{{company_signature}}",
  "is_active": true
}
```

- name tối đa 120 ký tự, subject 200, body 20.000; cả ba không được trống.
- Hiện chỉ hỗ trợ kind `INTERVIEW_INVITATION`. Không truyền is_default trong POST/PUT.
- Danh sách nhận page/page_size (tối đa 100), trả items/page/page_size/has_next, không có total. Nội dung mẫu nằm trong từng item.
- Bản ghi mẫu gồm id/name/kind/subject/body/is_active/is_default và thông tin người tạo/cập nhật, thời gian.
- Chưa có API xóa mẫu; dùng is_active=false. Phải đổi mặc định trước khi ngừng dùng mẫu mặc định.
- Lấy biến hợp lệ từ API variables; preview tự điền dữ liệu. Các biến lịch/hình thức/địa điểm chưa có dữ liệu vẫn giữ placeholder để bổ sung.

## Mã lỗi chính

| HTTP | Ý nghĩa |
|---|---|
| 401 | Chưa đăng nhập / token không hợp lệ |
| 403 | Không đủ quyền |
| 404 | Không tồn tại hoặc không được phân công |
| 409 | Sai trạng thái/revision, trùng yêu cầu, worker đã nhận, phiên đóng hoặc CV chưa pass; đọc lại dữ liệu trước khi thao tác tiếp |
| 422 | Dữ liệu không hợp lệ / chưa điền đủ |

Lỗi HTTP dùng cấu trúc lỗi chung của hệ thống. Lỗi gửi nền được phản ánh bằng status/last_error trong bản ghi thư.
