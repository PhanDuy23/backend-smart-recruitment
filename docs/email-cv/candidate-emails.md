# Thông báo đạt vòng CV — BE

Cập nhật: 03/11/2026. Chỉ triển khai BE, không thay FE. Chưa triển khai đặt lịch/mời phỏng vấn, thư từ chối, nhận diện phản hồi hoặc nhắc lịch tự động.

## Nghiệp vụ

`ACCEPTED` là tiếp nhận CV hợp lệ, không phải đạt sàng lọc. Chỉ HR đang phụ trách phiên OPEN được ghi kết quả sàng lọc PASSED/REJECTED cho CV đã tiếp nhận, còn tồn tại. HR Manager chỉ đọc kết quả và lịch sử, không quyết định/gửi thay HR. HR khác phiên không được đọc dữ liệu trao đổi. Phiên hết hạn nhận hồ sơ nhưng chưa đóng vẫn cho xử lý CV đã nhận.

HR đánh dấu PASSED → BE không gửi thư. HR xem mẫu → kiểm tra người nhận, chỉnh tiêu đề/nội dung → xác nhận gửi → BE lưu QUEUED. Worker gửi từ Gmail chung; From có tên bộ phận, Reply-To về Gmail chung; chữ ký có tên HR. Không gửi từ email cá nhân, không CC/BCC nhiều ứng viên.

Mẫu cảm ơn, thông báo qua vòng hồ sơ, đề nghị ứng viên phản hồi 2–3 khung giờ thuận tiện. Không tự hứa ngày giờ, không coi đây là lịch đã xác nhận hoặc offer. HR có thể chỉnh nội dung trước POST gửi. Người nhận gợi ý ưu tiên email trích xuất từ CV, dự phòng địa chỉ From của thư gốc; luôn yêu cầu HR xác nhận. Thiếu email hợp lệ thì preview trả null và POST không chấp nhận recipient rỗng/sai định dạng.

## API và thao tác FE tương ứng

Prefix `/api/v1/applications/{id}`. **id tạm thời là `gmail_cv_imports.id` (chuỗi 64 ký tự), không phải `cvs.id` UUID**, lấy từ `items[].id` trong GET phiên/cvs. Chưa thêm bảng applications. Các API cần JWT HR; HR Manager chỉ GET kết quả/lịch sử. Phản hồi `success/data`, không cache.

| Method / đường dẫn sau prefix | Chức năng | FE tương ứng sau này |
| --- | --- | --- |
| GET `/screening-result` | Kết quả/note/người/thời điểm | Đọc trạng thái sàng lọc |
| POST `/screening-result` | Ghi PASSED hoặc REJECTED, note tối đa 2000 ký tự; audit vào gmail_intake_events | HR đánh giá vòng CV |
| GET `/emails/cv-passed/preview` | recipient/source, subject/body, from_email/reply_to và cảnh báo kiểm tra | Mở mẫu email để chỉnh |
| POST `/emails/cv-passed` | 202, lưu yêu cầu gửi, không gọi Google trong request | HR nhấn Gửi |
| GET `/emails?page=1&page_size=20` | Lịch sử phân trang, trạng thái/lỗi và số lần gửi | Lịch sử trao đổi |
| POST `/emails/{email_id}/retry` | 202, chỉ FAILED → QUEUED; không tạo bản ghi mới | Thử gửi lại |

GET `/recruitment-sessions/{id}/cvs` trả thêm `screening_result`, `screening_note`, `screened_by`, `screened_at`; giữ các trường status cũ cho FE hiện hành.

POST đánh giá:

```json
{"result":"PASSED","note":"Kinh nghiệm phù hợp với yêu cầu JD."}
```

POST gửi, HR xác nhận recipient từ preview (subject 1–200, body plain text 1–20000 ký tự):

```json
{
  "idempotency_key": "719bfc51-e7b3-4426-918d-ab7c2c54ae64",
  "recipient": "candidate@example.com",
  "subject": "Thông báo kết quả vòng hồ sơ — Backend Developer",
  "body": "Chào anh/chị,\nHồ sơ đã qua vòng CV. Vui lòng phản hồi các khung giờ thuận tiện để trao đổi phỏng vấn.\nTrân trọng,\nBộ phận tuyển dụng"
}
```

Client sinh một UUID cho một ý định gửi, dùng lại cùng key và cùng nội dung khi request bị mất phản hồi. Khóa unique toàn bảng; đồng thời unique `(import_id,kind)` bảo đảm mỗi hồ sơ chỉ có một thông báo CV_PASSED. Key trùng nhưng khác payload/hồ sơ, hoặc cố tạo thông báo lần hai → 409. Lỗi gửi dùng retry cùng email_id, giữ nội dung đã duyệt; chưa hỗ trợ sửa thư FAILED hoặc gửi lại thông báo đã SENT.

## Trạng thái và xử lý lỗi

- QUEUED: HR đã xác nhận, chưa gọi Google.
- SENDING: worker đã nhận xử lý; tăng attempts. Transaction claim dùng row lock/skip locked và conditional UPDATE để tránh hai worker cùng gửi.
- SENT: Gmail trả message ID; không có nghĩa ứng viên đã đọc hoặc đã xác nhận phỏng vấn.
- FAILED: chưa gửi do mất quyền, cấu hình, Gmail trả 4xx hoặc phiên/HR/CV thay đổi. HR kiểm tra nguyên nhân rồi retry; không tự retry lỗi gửi.
- UNKNOWN: kết nối bị gián đoạn/Google 5xx/phản hồi không đủ hoặc tiến trình chết khi SENDING quá 10 phút. Có thể Gmail đã nhận thư; chặn retry tự động/thủ công qua endpoint này để tránh trùng. HR Manager kiểm tra Sent bằng `rfc822msgid:<giá trị rfc_message_id không có dấu <> ở API lịch sử>`. Hiện chưa có API đối soát/khôi phục UNKNOWN; không đổi sang FAILED rồi gửi lại khi chưa xác minh.

Không cho đổi PASSED sang REJECTED khi đã QUEUED/SENDING/SENT/UNKNOWN; tránh ứng viên nhận thông báo ngược kết quả. Worker kiểm tra lại CV còn tồn tại, kết quả PASSED, phiên OPEN, HR còn hoạt động/đang phụ trách và hộp gửi chưa đổi trước khi gọi Gmail. Thư đã gửi không bị sửa hoặc xóa để giữ lịch sử. Worker xử lý một thư/lượt (mặc định 5 giây), độc lập với quét nhận CV mặc định 24 giờ. Shutdown hủy worker; SENDING chưa chốt kết quả về UNKNOWN sau thời gian an toàn, không gửi lại mù.

## Cấu hình và Gmail OAuth

- `GMAIL__OUTBOUND_ENABLED=true`: bật worker; tắt chỉ dừng gửi, vẫn lưu được QUEUED và vẫn nhận CV.
- `GMAIL__OUTBOUND_INTERVAL_SECONDS=5`: 2–300 giây.
- `GMAIL__SENDER_NAME`: tên bộ phận gửi, mặc định Bộ phận tuyển dụng; không dùng header chứa xuống dòng.
- Gmail dùng `gmail.readonly` + `gmail.send`, MIME UTF-8 và base64url theo [hướng dẫn Google](https://developers.google.com/workspace/gmail/api/guides/sending).
- HR Manager kết nối lại một lần để cấp quyền gửi; code không tự thêm quyền vào token đang có. Không lưu mật khẩu Gmail cá nhân/SMTP trong DB.

Không coi Gmail phản hồi lỗi 403 là chắc chắn do scope: thông báo yêu cầu kiểm tra quyền/quota. Token hoặc nội dung phản hồi nhạy cảm từ Google không ghi log/lỗi trả người dùng.

## Database

**Sửa `gmail_cv_imports`:**

| Trường | Kiểu | Ý nghĩa |
| --- | --- | --- |
| screening_result | VARCHAR(20), NOT NULL, default PENDING, CHECK PENDING/PASSED/REJECTED | Kết quả vòng CV, độc lập intake_status |
| screening_note | TEXT NULL | Ghi chú HR |
| screened_by | UUID NULL, FK users RESTRICT | HR ghi quyết định gần nhất |
| screened_at | TIMESTAMPTZ NULL | Thời điểm ghi quyết định |

Audit trước/sau dùng bảng **gmail_intake_events đã có**, action screening_passed/screening_rejected, không tạo bảng lịch sử khác.

**Thêm một bảng `candidate_emails`:**

| Trường | Kiểu/ý nghĩa |
| --- | --- |
| id | UUID PK, ID thư |
| import_id | VARCHAR(64) FK gmail_cv_imports RESTRICT, index; hồ sơ nhận |
| session_id | UUID FK recruitment_sessions RESTRICT; phiên lúc xác nhận gửi |
| kind | VARCHAR(40); hiện CV_PASSED, dành mở rộng loại thư sau |
| idempotency_key | UUID UNIQUE; chống request gửi trùng |
| mailbox | VARCHAR(255); hộp gửi cố định cho yêu cầu |
| recipient | VARCHAR(255); một người nhận HR đã xác nhận |
| subject | VARCHAR(200); tiêu đề đã duyệt |
| body | TEXT; nội dung plain text đã duyệt |
| requested_by | UUID FK users RESTRICT; HR xác nhận gửi gần nhất |
| status | VARCHAR(20), CHECK 5 trạng thái trên, index |
| attempts | INTEGER default 0; số lượt worker nhận xử lý |
| rfc_message_id | VARCHAR(255) UNIQUE; Message-ID cố định, dùng đối soát Sent |
| gmail_message_id / gmail_thread_id | VARCHAR(255) NULL; ID Gmail khi gửi thành công |
| last_error | TEXT NULL; nguyên nhân gần nhất, không chứa token |
| started_at / sent_at | TIMESTAMPTZ NULL; bắt đầu lần gửi và Gmail chấp nhận |
| created_at / updated_at | TIMESTAMPTZ; tạo/cập nhật |

Unique `(import_id,kind)` chặn thông báo đạt CV lần hai. Vì dùng một bản ghi cho retry, lịch sử lưu nội dung đã duyệt, số lần thử và lỗi gần nhất; chưa lưu từng phản hồi HTTP của mọi lần thử.

Migration `d02ca45ef678` sau `ce12ad34bf56`. DB đúng chuỗi dùng Alembic upgrade head. DB dev có revision legacy đã áp dụng script:

```powershell
.\.venv\Scripts\python.exe scripts/apply_candidate_emails_legacy.py
```

Script idempotent, giữ revision; không tạo thư hoặc đổi dữ liệu sàng lọc cũ sang PASSED. Bản ghi hiện có mặc định PENDING; downgrade từ chối nếu đã có thư/quyết định để tránh mất lịch sử.

## Kiểm thử

Test tạm chạy trên SQLite trong bộ nhớ, Gmail giả lập: đánh giá không gửi, preview email, MIME Unicode chỉ một người nhận, idempotency/khác payload, chặn Manager/HR khác, intake chưa tiếp nhận, phiên đóng, đổi HR khi đang chờ, FAILED/retry cùng bản ghi, UNKNOWN/stale SENDING không gửi lại, lỗi Google phân loại an toàn, header injection, OAuth xin đủ hai quyền, API JWT/validation/202/no-store/lịch sử. Sau khi kiểm thử xóa file test tạm theo yêu cầu. Không gửi email thật và không lưu thư test vào DB chính.

Kết quả: 48 test BE qua, gồm 16 test tạm cho tính năng này và 32 test hồi quy nhận CV/JD. Đã kiểm tra schema OpenAPI có 6 API mới và container Dishka tạo được worker. DB dev sau migration có 15 hồ sơ ở screening PENDING, `candidate_emails` có 0 bản ghi. Server HTTP không được khởi động lại trong lần kiểm tra này; dùng Swagger khi chạy BE để tích hợp. Kiểm tra gửi Gmail thật cần chủ hộp thư cấp quyền gửi và HR chủ động xác nhận người nhận.
