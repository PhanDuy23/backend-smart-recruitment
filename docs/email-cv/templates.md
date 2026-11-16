# Mẫu email do HR Manager quản lý

Cập nhật 16/11/2026. Chỉ triển khai BE, không sửa hoặc push FE. Mẫu thư mời không còn viết cứng trong hàm preview; nội dung mặc định khởi tạo bằng migration và được chỉnh sửa qua API.

## Nghiệp vụ

- HR Manager tạo/sửa mẫu, ngừng sử dụng mẫu và đặt mẫu mặc định.
- HR xem các mẫu đang hoạt động, chọn một mẫu khi soạn; không sửa mẫu chung.
- Hiện hỗ trợ loại `INTERVIEW_INVITATION`: gộp pass CV và thư mời phỏng vấn. Những loại thư khác bổ sung khi triển khai nghiệp vụ tương ứng.
- Mỗi loại tối đa một mẫu mặc định đang hoạt động; không cho ngừng dùng mẫu mặc định khi chưa chọn mẫu khác. Không xóa vật lý mẫu, dùng `is_active=false`.
- Preview không gửi mail. HR sửa bản thư riêng rồi gọi API gửi hiện có. Worker chỉ gửi `candidate_emails.subject/body` đã chốt, không đọc lại template; sửa mẫu/công ty sau đó không thay đổi thư đang chờ hoặc đã gửi.
- Không có HTML, logo đính kèm, lịch ICS hoặc template engine chạy biểu thức. Nội dung là văn bản thuần có xuống dòng.

## Bảng mới `email_templates`

| Cột | Kiểu | Chức năng |
|---|---|---|
| id | UUID, PK | Mã mẫu |
| name | VARCHAR(120), NOT NULL | Tên hiển thị cho HR chọn |
| kind | VARCHAR(40), NOT NULL | Loại thư, hiện là INTERVIEW_INVITATION |
| subject | VARCHAR(200), NOT NULL | Mẫu tiêu đề có biến |
| body | TEXT, NOT NULL | Mẫu nội dung có biến, API tối đa 20.000 ký tự |
| is_active | BOOLEAN, mặc định true | Còn được sử dụng |
| is_default | BOOLEAN, mặc định false | Mẫu mặc định cho loại thư |
| created_by | UUID nullable, FK users.id | HR Manager tạo mẫu; null với seed hệ thống |
| updated_by | UUID nullable, FK users.id | HR Manager cập nhật gần nhất |
| created_at | TIMESTAMPTZ | Ngày tạo |
| updated_at | TIMESTAMPTZ | Ngày cập nhật |

Partial unique index trên `kind` khi `is_default AND is_active`; CHECK mẫu mặc định phải hoạt động. Thay đổi mẫu được tuần tự bằng khóa bản ghi công ty trong transaction; unique index bảo vệ ràng buộc ở DB. Mẫu không lưu thông tin cá nhân ứng viên. Không sửa thêm bảng gửi thư.

Migration `a17de9c526b8` sau `f63b092d81a4`, tạo bảng và một mẫu mặc định “Thông báo đạt CV và thư mời phỏng vấn”. Migration đã chạy vào DB cấu hình. Mẫu seed dùng biến, không chứa tên/email ứng viên cố định. Downgrade xóa bảng và các mẫu đã tạo; không dùng nếu cần giữ cấu hình mẫu.

## API

Đường dẫn gốc `/api/v1/email-templates`. Các API yêu cầu đăng nhập và trả `{success, data}`, `Cache-Control: no-store`.

| API | Quyền | Chức năng |
|---|---|---|
| GET `/email-templates/variables` | HR, HR Manager | Danh mục tên biến, nhãn và placeholder |
| GET `/email-templates?page=1&page_size=20` | HR, HR Manager | Danh sách mẫu hoạt động, trả items/page/page_size/has_next |
| GET `/email-templates?include_inactive=true` | HR Manager | Xem cả mẫu ngừng dùng |
| POST `/email-templates` | HR Manager | Tạo mẫu, HTTP 201; mẫu mới chưa là mặc định |
| PUT `/email-templates/{id}` | HR Manager | Thay toàn bộ cấu hình có thể sửa, gồm is_active |
| POST `/email-templates/{id}/default` | HR Manager | Đặt mặc định, bỏ mặc định cũ trong cùng transaction |

POST/PUT dùng body sau (PUT yêu cầu gửi đủ name/subject/body, không phải PATCH):

```json
{
  "name": "Thư mời phỏng vấn chuyên môn",
  "kind": "INTERVIEW_INVITATION",
  "subject": "Thư mời phỏng vấn — {{position}} | {{company_name}}",
  "body": "Chào {{candidate_name}},\nBạn đã vượt qua vòng CV. Chúng tôi mời bạn phỏng vấn vị trí {{position}}.\nThời gian: {{interview_schedule}}\nHình thức: {{interview_mode}}\nĐịa điểm/Link: {{interview_location}}\n\nTrân trọng,\n{{hr_name}}\n{{company_signature}}",
  "is_active": true
}
```

Preview hiện có: `GET /api/v1/cvs/{cv_id}/emails/interview-invitation/preview?template_id={id}`. Bỏ `template_id` thì lấy mẫu mặc định hoạt động. Response thêm `template_id`, `template_name`; các trường recipient/subject/body/variables/from_email/reply_to giữ tương thích demo FE hiện có. Chọn ID không tồn tại/ngừng dùng hoặc thiếu mặc định trả 409 để cấu hình lại, không âm thầm dùng nội dung viết trong code.

## Biến và cách điền

Danh sách cho phép: candidate_name, candidate_email, candidate_phone, position, interview_schedule, interview_mode, interview_location, hr_name, hr_email, hr_phone, company_name, company_address, company_phone, company_email, company_website, company_signature.

- BE thay biến từ thông tin ứng viên/JD/HR/công ty hiện có. Lịch lấy từ `cvs.interview_schedule` nếu có.
- Chưa có lịch/hình thức/địa điểm thì giữ `{{interview_schedule}}`, `{{interview_mode}}`, `{{interview_location}}` để HR điền; không tự coi địa chỉ công ty là địa điểm phỏng vấn.
- Thông tin tùy chọn khác bị thiếu được thay bằng chuỗi trống. HR kiểm tra lại các dòng còn trống.
- Từ chối biến ngoài danh sách hoặc cú pháp sai, trường trống, tiêu đề có ký tự điều khiển bằng 422.
- Thay biến đúng một lượt, không chạy Python/Jinja, không đọc thuộc tính hoặc mở rộng biến lồng trong dữ liệu. POST gửi thư vẫn từ chối nội dung còn `{{` và kiểm tra email/độ dài. Nội dung sau điền biến quá dài phải được HR rút gọn trước khi gửi.

## Kiểm thử

Kiểm tra bằng SQLite tạm và mock Gmail: validation biến/cú pháp/header; render một lượt; phân quyền; tạo/sửa/ngừng dùng; đổi mặc định; chọn mẫu cụ thể; sửa mẫu phản ánh preview mới và không thay đổi thư đã đưa hàng đợi; API auth/201/422/no-store. Kết quả: 214 test toàn BE qua, gồm 4 test tạm cho quản lý mẫu; container/OpenAPI hợp lệ. Không gửi email thật hoặc tạo dữ liệu test trong DB chính. File test tạm được xóa sau khi chạy theo yêu cầu dự án.
