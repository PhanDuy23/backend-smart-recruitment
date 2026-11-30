# Gửi email ứng viên — BE

**Tài liệu tích hợp FE mới nhất:** [sendmailpasscv.md](sendmailpasscv.md), gồm nháp, gửi, hủy chờ, quyền theo role và trạng thái. Các phần dưới mô tả các đợt triển khai trước.

Mẫu mặc định hiện được lấy từ bảng `email_templates`, có API để HR Manager chỉnh sửa. Xem [Quản lý mẫu email](templates.md). Preview nhận thêm `template_id` tùy chọn; API gửi vẫn nhận nội dung cuối do HR xác nhận.

Phần đầu mô tả luồng cũ theo Gmail (03/11/2026). Luồng soạn thư mời theo `cv_id` triển khai ngày 16/11/2026 được mô tả ở phần cuối tài liệu. Chỉ triển khai BE, không thay FE; chưa triển khai quản lý lịch, thư từ chối, nhận diện phản hồi hoặc nhắc lịch tự động.

## Nghiệp vụ

`ACCEPTED` là tiếp nhận CV hợp lệ, không phải đạt sàng lọc. HR được phân công xử lý CV ngay trong phiên: trước khi ghi PASSED/REJECTED, FE gọi `POST /recruitment-sessions/{session_id}/cvs/{import_id}/decision` với `action=approve` để tiếp nhận CV (idempotent nếu đã ACCEPTED), rồi mới gọi API screening. Không yêu cầu HR Manager xử lý thay. CV `INVALID` không được sàng lọc. HR Manager chỉ đọc kết quả và lịch sử; HR khác phiên không được đọc dữ liệu trao đổi. Phiên hết hạn nhận hồ sơ nhưng chưa đóng vẫn cho xử lý CV đã nhận.

HR đánh dấu PASSED → BE không gửi thư. HR xem mẫu → kiểm tra người nhận, chỉnh tiêu đề/nội dung → xác nhận gửi → BE lưu QUEUED. Worker gửi từ Gmail chung; From có tên bộ phận, Reply-To về Gmail chung; chữ ký có tên HR. Không gửi từ email cá nhân, không CC/BCC nhiều ứng viên.

CV status giữ nguyên enum DB lịch sử `DRAFT`/`ACTIVE`/`ARCHIVED`; các trạng thái tuyển dụng thêm sau dùng nhãn DB chữ thường như `cv_passed`. ORM ánh xạ rõ hai nhóm nhãn để cập nhật trạng thái không lỗi.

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
# Thư mời phỏng vấn theo CV — cập nhật 16/11/2026

Luồng mới chỉ phụ trách **soạn và gửi thư**, không thay đổi API hay logic đánh dấu pass CV của module CV. Điều kiện là `cvs.status = cv_passed`, phiên OPEN và người gửi là HR đang được phân công. HR Manager được xem lịch sử, không gửi thay HR. CV từ Gmail và upload đều dùng cùng API theo `cv_id`.

1. HR đã chốt lịch qua liên lạc riêng và đánh dấu pass bằng chức năng hiện có.
2. Mở preview: BE lấy ứng viên, JD của phiên, HR hiện tại và bản ghi đầu tiên trong `company_profile` (hiện chỉ có một công ty).
3. HR chỉnh người nhận, tiêu đề và nội dung; điền thời gian, hình thức và địa chỉ/link họp. Lịch text có sẵn từ `cvs.interview_schedule` được đưa vào mẫu, không tự sửa lịch.
4. Nhấn gửi: lưu nguyên nội dung đã duyệt vào `candidate_emails` với trạng thái QUEUED; HTTP trả 202, **không đồng nghĩa đã gửi thành công**. Không gửi khi preview hoặc khi đánh dấu pass.
5. Worker Gmail hiện có gửi nền, kiểm tra lại HR còn hoạt động, CV/ứng viên còn tồn tại, đúng phiên đang mở, đúng HR và CV vẫn pass. Giao diện đọc lịch sử để biết SENT/FAILED/UNKNOWN.

| API | Chức năng |
|---|---|
| `GET /api/v1/cvs/{cv_id}/emails/interview-invitation/preview` | Người nhận, mẫu tiêu đề/nội dung, `variables`, From/Reply-To |
| `POST /api/v1/cvs/{cv_id}/emails` | HR xác nhận gửi một thư `INTERVIEW_INVITATION`, trả 202 |
| `GET /api/v1/cvs/{cv_id}/emails?page=1&page_size=20` | Lịch sử thư theo CV; tối đa 100/trang |
| `POST /api/v1/cvs/{cv_id}/emails/{email_id}/retry` | Thử lại thư FAILED; QUEUED trả bản ghi hiện có |

Body POST gửi:

```json
{
  "idempotency_key": "3dafb360-7007-4f9f-a24c-27dd8fae2882",
  "recipient": "candidate@example.com",
  "subject": "Thư mời phỏng vấn — Backend | TalentBridge",
  "body": "Chào bạn, bạn đã vượt qua vòng CV. Lịch đã trao đổi: 09:00 ngày 20/11/2026 (UTC+7). Hình thức: Online. Link: https://meet.example.com/interview"
}
```

Preview trả biến: `candidate_name`, `candidate_email`, `candidate_phone`, `position`, `interview_schedule`, `hr_name`, `hr_email`, `hr_phone`, `company_name`, `company_address`, `company_phone`, `company_email`, `company_website`, `company_signature`. Không có email ứng viên hợp lệ thì `recipient=null`, HR phải bổ sung địa chỉ hợp lệ. BE không tự dùng email công ty làm người nhận. From/Reply-To luôn là mailbox tuyển dụng cấu hình, HR không được giả mạo người gửi.

Mẫu mặc định đã điền tên/vị trí/công ty/chữ ký và lịch text nếu có. Các ô chưa có dữ liệu giữ `{{interview_schedule}}`, `{{interview_mode}}`, `{{interview_location}}` để HR thay; POST từ chối tiêu đề/nội dung còn `{{`. FE có thể dùng `variables` để hỗ trợ chèn thông tin; BE lưu và gửi nội dung cuối cùng, không chạy template do người dùng cung cấp. Nội dung hiện là **text/plain**, giữ xuống dòng; chưa có HTML, file đính kèm, ICS hoặc lưu nháp trên server.

Chống trùng: một thư mời ban đầu/CV (`cv_id`, `kind` unique). Cùng idempotency key và cùng nội dung trả bản ghi hiện có; đổi nội dung hoặc dùng key khác sau khi đã tạo thư trả 409. Key được kiểm soát toàn hệ thống. Không tự retry SENT/UNKNOWN; UNKNOWN phải đối chiếu Gmail Sent bằng Message-ID trước. Thay đổi/hủy lịch, gửi nhiều vòng và gửi hàng loạt chưa thuộc phạm vi này.

## Thay đổi DB cho luồng mới

Không thêm bảng. Migration `f63b092d81a4` sau migration công ty `c72a61d48f90` sửa `candidate_emails`:

| Thay đổi | Ý nghĩa |
|---|---|
| Thêm `cv_id` UUID nullable, FK `cvs.id`, ON DELETE RESTRICT, index | Liên kết thư mời trực tiếp đến CV |
| `import_id` cho phép null | Hỗ trợ CV upload không có bản ghi nhập Gmail |
| Unique (`cv_id`, `kind`) | Chống tạo thư mời ban đầu trùng |

Thư cũ giữ nguyên `import_id`, `cv_id=null` và worker tiếp tục dùng kiểm tra screening của luồng cũ. API cũ `/applications/...` giữ nguyên để tương thích; tích hợp mới dùng `/cvs/...`. Không backfill hoặc thay đổi kết quả CV. Downgrade từ chối nếu còn thư với `import_id=null`, tránh xóa mất dữ liệu gửi thư upload.

Kiểm thử dùng SQLite tạm và mock Gmail, không gửi email thật và không tạo dữ liệu ứng viên test trong DB cấu hình. Kiểm tra preview, gửi hàng đợi, idempotency, phân quyền, điều kiện pass/phiên, worker gửi đúng một lần, retry FAILED và chặn UNKNOWN. Kết quả: 215 test toàn BE qua (gồm 5 test tạm ban đầu); sau đó bổ sung kiểm thử API và worker legacy, cả 7 test tạm đều qua. OpenAPI đã có đủ 4 thao tác mới, container ứng dụng khởi tạo được. Migration `f63b092d81a4` đã áp dụng vào DB cấu hình. File test tạm được xóa sau khi chạy theo yêu cầu dự án.

---
