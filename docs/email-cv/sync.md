# Nhận CV từ Gmail và lưu lên S3

## Phạm vi

Ứng viên gửi email có CV đính kèm vào Gmail tuyển dụng. HR hoặc Trưởng HR gọi API để đọc thư trong Inbox, tải CV lên bucket S3 riêng tư và tạo hồ sơ trong DB. Admin không có quyền đồng bộ. Trưởng HR vẫn là người cấp quyền kết nối Gmail.

Chỉ nhận PDF/DOCX, tối đa theo `UPLOAD__MAX_FILE_SIZE_MB` (mặc định 10 MB). File được kiểm tra định dạng cơ bản. Chưa tự chạy định kỳ, chưa phân loại JD và chưa gọi AI trích xuất. Candidate tạm lấy tên file, chưa coi địa chỉ người gửi là email của ứng viên; người gửi có thể là người giới thiệu.

## Cấu hình

```dotenv
S3__BUCKET=your-private-cv-bucket
S3__REGION=ap-southeast-1
S3__PREFIX=cv/email
```

Local đã lấy tên bucket và region từ Terraform outputs nếu chưa có cấu hình. `boto3` dùng AWS credentials của profile mặc định, biến môi trường của tiến trình hoặc IAM role khi deploy. Không ghi access key vào source code. IAM cần quyền `s3:PutObject` trên prefix chứa CV. Bucket không cần public và không thêm public ACL.

Nếu máy chưa có credentials, cấu hình profile bằng `aws configure` hoặc đăng nhập profile SSO đang dùng. Nếu dùng profile khác mặc định, đặt `$env:AWS_PROFILE="ten-profile"` trong terminal chạy backend trước khi khởi động. Chỉ có bucket Terraform chưa đủ để backend có quyền upload.

```powershell
uv sync
uv run python src/main.py
```

Máy/DB có lịch sử Alembic đầy đủ có thể chạy `uv run alembic upgrade head`. DB local hiện từng ghi revision `99104bc01487` không có trong checkout, nên phải đối chiếu lịch sử trước khi upgrade; không tự `stamp head`. Lần triển khai này kiểm tra DB rồi áp dụng riêng migration tạo `gmail_cv_imports` khi bảng chưa tồn tại, không sửa revision.

## API đồng bộ

`POST /api/v1/email-cv/sync?max_messages=10`

- Authorize bằng JWT của HR hoặc Trưởng HR; Gmail đã kết nối.
- Không có request body. `max_messages`: từ 1 đến 50, mặc định 10 email mỗi trang.
- Tìm thư trong Inbox có đính kèm, không lấy Sent/Spam/Trash. Có thể nhập cả thư cũ còn trong Inbox; chưa có bộ lọc mã JD.
- Duyệt cả các phần MIME lồng nhau, mỗi file PDF/DOCX hợp lệ tạo một CV.
- Trả `next_page_token` nếu còn trang; truyền lại dưới query `page_token` để đọc trang tiếp. Nếu chỉ gọi trang đầu, thư cũ ở các trang sau chưa được duyệt.
- Nếu có file lỗi, xử lý các file khác và trả lỗi theo từng file. Chạy lại **cùng trang** để thử lại file lỗi trước khi chuyển trang.
- `success: true` nghĩa lượt đồng bộ hoàn tất; xem `failed` và `items` để biết kết quả từng file.

```json
{
  "success": true,
  "data": {
    "messages_scanned": 1,
    "imported": 1,
    "skipped": 0,
    "failed": 0,
    "items": [
      {
        "message_id": "google-message-id",
        "filename": "CV.pdf",
        "status": "imported",
        "cv_id": "uuid",
        "cv_file_id": "uuid"
      }
    ],
    "next_page_token": null
  }
}
```

`skipped`: đã nhập trước đó hoặc định dạng không hỗ trợ. `failed`: file rỗng/quá lớn/sai định dạng, Google/S3/DB có lỗi. Kết nối Gmail chưa sẵn sàng trả 409; thiếu cấu hình S3 trả 503; sai quyền trả 403; thiếu JWT trả 401.

## DB và chống trùng

Thêm bảng `gmail_cv_imports`:

| Cột | Nội dung |
| --- | --- |
| `id` | SHA-256 của mailbox + message ID + part ID, khóa chính chống trùng |
| `mailbox` | Hộp thư nhận CV |
| `message_id`, `part_id` | ID email và phần đính kèm trong Gmail |
| `sender`, `subject` | Người gửi và tiêu đề email để truy vết |
| `filename`, `s3_key` | Tên gốc và key file trên S3 |
| `cv_id`, `cv_file_id` | Hồ sơ và file CV được tạo |
| `imported_at` | Thời điểm nhập thành công |

Không thêm cột vào các bảng cũ. Khi nhập thành công sẽ thêm dữ liệu vào `candidates`, `cvs`, `cv_files` và `gmail_cv_imports` trong cùng transaction. CV có trạng thái `draft`, xử lý `pending`; `cv_files.file_path` chứa `s3://bucket/key`. Tên file chỉ dùng làm tên hiển thị; S3 key được tạo từ định danh, tránh tên file trùng nhau.

Khóa transaction PostgreSQL theo file giúp hai worker không nhập trùng cùng một đính kèm. S3 không cùng transaction với DB: nếu DB lỗi sau upload, có thể còn object trên S3; chạy lại dùng cùng key và hoàn tất DB, không tạo object mới. Không tự xóa object khi kết quả commit chưa rõ. Bảng chỉ ghi nhận nhập **thành công**, file lỗi có thể thử lại.

Chống trùng theo email/file đính kèm, chưa chống cùng nội dung CV được gửi trong hai email khác nhau. Xóa CV khỏi DB không tự xóa dấu nhập Gmail, nên đồng bộ không khôi phục CV đã xóa. Luồng upload CV thủ công hiện vẫn lưu local; luồng Gmail này lưu S3. Chưa có API tải CV từ S3 và chưa có worker xử lý CV pending.

## Kiểm tra thủ công

1. Dùng email khác gửi một CV PDF/DOCX vào Gmail tuyển dụng.
2. Trong Swagger, Authorize HR/Trưởng HR rồi gọi `/email-cv/sync`.
3. Kiểm tra `imported`, các bảng CV và object trong S3 console.
4. Gọi lại cùng trang: file vừa nhập phải chuyển thành `skipped`, không tạo thêm hồ sơ/file.

Tham khảo: [Gmail list messages](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list), [Gmail attachment API](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages.attachments/get).

## Phân loại CV theo phiên tuyển dụng

Migration `cd54fb13a894` thêm `recruitment_sessions.intake_code` (duy nhất, lowercase) và thông tin hàng chờ trên `gmail_cv_imports`. Các phiên mẫu dùng `be001`, `fe001`, `sale001`. Mã thuộc **phiên tuyển dụng**, không thuộc JD vì một JD có thể dùng cho nhiều đợt.

Với hộp thư gốc `<local>@gmail.com`, công bố địa chỉ `<local>+be001@gmail.com`. Sync đọc To/Cc/Delivered-To/X-Original-To (giữ cả header trùng tên); có thể dùng `[BE001]` trong Subject khi không có alias. Nhiều mã hoặc alias/Subject mâu thuẫn phải phân loại thủ công. Chỉ so khớp alias đúng mailbox/domain cấu hình; không suy luận JD từ nội dung CV.

- `PENDING_REVIEW`: phiên OPEN, JD APPROVED, chưa quá hạn nhận, HR được phân công còn hoạt động và có role HR.
- `UNASSIGNED`: tìm được phiên hợp lệ nhưng chưa có HR hợp lệ.
- `UNCLASSIFIED`: thiếu/không rõ mã, mã không tồn tại, mã mâu thuẫn hoặc phiên không nhận hồ sơ.

Kết quả sync bổ sung `recruitment_session_id`, `assigned_hr_id`, `intake_status`, `routing_reason` cho file mới nhập. Người phụ trách lấy từ phiên; không dùng người bấm sync. DB lưu liên kết phiên, không sao chép HR để tránh lệch khi đổi phân công. Chưa tạo application và chưa tự chạy AI. Các bản ghi đã nhập trước migration giữ UNCLASSIFIED/NOT_ROUTED; sync lại vẫn bỏ qua file cũ, chưa tự phân loại lại.

Phạm vi này mới lưu metadata hàng chờ; chưa có API/FE duyệt tiếp nhận hoặc giới hạn danh sách hàng chờ theo HR. `POST /api/v1/cvs/filter` là **kho CV theo phiên** — không lọc theo intake Gmail (xem đoạn dưới); chưa phải API hàng chờ phân quyền.

DB cũ có revision ngoài checkout: dùng `python scripts/apply_intake_schema_legacy.py` để áp dụng riêng migration mới, giữ revision; không stamp hoặc tự chạy toàn bộ migration trên DB này. `python scripts/seed_demo_jobs.py` điền mã vào các phiên mẫu, chạy lại không tạo trùng. DB có lịch sử đầy đủ dùng Alembic upgrade bình thường.

Kiểm thử: `python -m pytest tests/email_cv/test_routing.py -q`.

## API/FE hàng chờ tiếp nhận (HR Manager)

Màn `CV tiếp nhận` nằm tại `/dashboard?section=email`, thay mục Email tuyển dụng mẫu. Đăng nhập `hr_manager` để dùng kết nối Gmail, sync theo trang và kiểm tra CV. Chưa triển khai danh sách riêng cho HR; tất cả endpoint hàng chờ yêu cầu `require_hr_manager`.

- `GET /api/v1/email-cv/intake?page=1&page_size=20&status=UNCLASSIFIED&search=...`: danh sách phân trang, lọc trạng thái/tìm tên file, người gửi, tiêu đề.
- `GET /api/v1/email-cv/intake/sessions`: phiên OPEN, JD APPROVED và còn hạn nhận.
- `GET /api/v1/email-cv/intake/{id}`: email metadata, phiên, trạng thái và lịch sử xử lý. Không trả nội dung HTML của email hoặc khóa S3.
- `GET /api/v1/email-cv/intake/{id}/file`: lấy file qua BE có kiểm tra quyền; FE xem PDF hoặc tải PDF/DOCX, không public bucket.
- `POST /api/v1/email-cv/intake/{id}/decision`: `{ "action": "assign", "session_id": "<uuid>", "reason": "..." }`, `{ "action": "accept", "reason": "..." }` hoặc `{ "action": "reject", "reason": "Bắt buộc" }`.

Gán phiên không yêu cầu HR được phân công ở giai đoạn này. Tiếp nhận bắt buộc có phiên hợp lệ. Quyết định cuối không sửa ngược, yêu cầu lặp cùng quyết định không thêm lịch sử; khóa bản ghi khi quyết định. Bảng `gmail_intake_events` ghi người, thời điểm, lý do, phiên của từng thao tác. Migration `de65ac24b905`; DB legacy dùng lại script apply riêng để giữ revision hiện có.

POST `/cvs/filter` (CV Hub) **không** ẩn CV theo trạng thái intake Gmail; mọi CV thuộc phiên có thể hiện ở danh sách filter dù `gmail_cv_imports.intake_status` chưa `ACCEPTED`. CV từ email vẫn **PENDING** xử lý AI trong DB; **chưa tự trích xuất AI hoặc tạo application**. Không đồng nghĩa ứng viên đạt sàng lọc/được tuyển.

FE gọi `/api/v1/email-cv` cùng origin, Vite proxy tới `VITE_APP_API_URL`. Khởi động lại Vite sau khi sửa cấu hình. Trên production cần reverse proxy đường dẫn này tới BE. OAuth callback phải dùng cùng hostname với FE để nhận cookie (local: dùng `localhost` nhất quán, tránh trộn `127.0.0.1`). Khi deploy khác domain, đặt callback qua origin/proxy của FE và đăng ký URI tương ứng ở Google. Google trả kết quả JSON tại callback; đóng cửa sổ Google rồi kiểm tra lại kết nối trên FE.

Kiểm thử bổ sung: `python -m pytest tests/email_cv tests/cv/list_filter_test.py -q`; FE `vitest run src/test/unit/gmail-intake.test.tsx`.


## Đồng bộ tự động

Worker tự đồng bộ dùng historyId, checkpoint DB, lock và backoff; chu kỳ hiện tại 24 giờ (86400 giây). Luồng nhập thủ công trong tài liệu này vẫn được giữ. Xem [EMAIL-AUTO-001](auto-sync.md) để biết cấu hình, migration, các trường DB và hành vi phục hồi.
