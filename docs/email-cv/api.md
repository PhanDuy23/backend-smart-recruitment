# API kết nối Gmail tuyển dụng

Phạm vi hiện tại: kết nối OAuth và lưu thông tin truy cập Gmail. Chưa đọc danh sách thư, tải CV, phân loại JD hay nhập hồ sơ.

## 1. Cấu hình và khởi động

`.env` cần có:

```dotenv
GMAIL__CLIENT_ID=<OAuth Web client ID>
GMAIL__CLIENT_SECRET=<OAuth client secret>
GMAIL__REDIRECT_URI=http://localhost:8000/api/v1/email-cv/oauth/callback
GMAIL__MAILBOX=hoanghaothien000@gmail.com
GMAIL__TOKEN_ENCRYPTION_KEY=<Fernet key>
```

`GMAIL__TOKEN_ENCRYPTION_KEY` là khóa mã hóa token trong database, khác khóa JWT và Client Secret. Đã tạo khóa local trong lần triển khai nếu chưa có biến này; không in giá trị ra log/chat. Giữ khóa ổn định giữa các lần khởi động và giữa các instance, lưu backup an toàn. Nếu môi trường khác chưa có khóa, tạo bằng:

```powershell
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Điền kết quả vào môi trường triển khai, không commit khóa thật. Đổi/mất khóa thì không giải mã được token đã lưu và phải kết nối lại Gmail.

```powershell
uv sync
uv run alembic upgrade head
```

Khởi động lại backend. Migration `f25c8e03b721` tạo `gmail_oauth_states` và `gmail_connections`; không sửa dữ liệu users/CV. Chỉ hỗ trợ một kết nối hộp thư tuyển dụng chung, không phải mỗi user một Gmail.

## 2. Các endpoint

| Method | Endpoint | Quyền | Chức năng |
| --- | --- | --- | --- |
| POST | `/api/v1/email-cv/oauth/start` | HR Manager, Bearer JWT | Tạo link cấp quyền Gmail. |
| GET | `/api/v1/email-cv/oauth/callback` | Google redirect, state và cookie hợp lệ | Hoàn tất kết nối, không dùng JWT trong URL. |
| GET | `/api/v1/email-cv/connection` | HR Manager, Bearer JWT | Xem trạng thái; làm mới access token khi gần/hết hạn. |

Admin chỉ quản lý tài khoản, không có quyền cấu hình Gmail. HR thường, HM và Technical Interviewer cũng không gọi được hai API cấu hình này. Đổi quyền không cần migration: cột `gmail_oauth_states.admin_id` giữ tên kỹ thuật cũ nhưng lưu ID của HR Manager khởi tạo; `connected_by` ghi nhận người kết nối.

### Bắt đầu kết nối

`POST /api/v1/email-cv/oauth/start` không cần body. Response:

```json
{
  "success": true,
  "data": {
    "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?...",
    "expires_in": 600
  }
}
```

Backend đặt cookie HttpOnly, SameSite=Lax, hết hạn sau 10 phút; khi callback HTTPS thì bật Secure. State được lưu dạng hash, PKCE verifier được mã hóa. Chỉ cấp scope `gmail.readonly`, yêu cầu offline access và consent để nhận refresh token.

Mở link ngay trong cùng trình duyệt đã gọi API. Chọn Gmail cấu hình và đồng ý quyền đọc thư. Mỗi lần bắt đầu mới sẽ thay cookie của luồng trước trong cùng trình duyệt; không thực hiện nhiều luồng song song ở nhiều tab.

### Callback

Google tự gọi URI đã đăng ký, kèm `code` và `state`. Không tự nhập mã hoặc gửi token JWT tới callback.

Callback kiểm tra state dùng một lần, hạn dùng, browser cookie, quyền HR Manager khởi tạo, PKCE và quyền Google đã cấp. Backend gọi Gmail `users/me/profile` để kiểm tra đúng `GMAIL__MAILBOX`, rồi lưu access/refresh token đã mã hóa bằng Fernet. Chọn sai hộp thư, thiếu scope/refresh token hoặc từ chối quyền không ghi đè kết nối cũ.

Thành công hiển thị JSON trong trình duyệt:

```json
{"success": true, "data": {"connected": true, "mailbox": "hoanghaothien000@gmail.com"}}
```

Không trả access/refresh token Google cho client. Callback xóa cookie của luồng sau khi xử lý; muốn thử lại cần gọi `/oauth/start` để lấy link mới.

### Trạng thái kết nối

`GET /api/v1/email-cv/connection` trả:

```json
{
  "success": true,
  "data": {
    "configured": true,
    "connected": true,
    "mailbox": "hoanghaothien000@gmail.com",
    "requires_reconnect": false,
    "connected_at": "2026-10-26T08:00:00Z",
    "access_token_expires_at": "2026-10-26T09:00:00Z"
  }
}
```

Chưa kết nối thì `connected=false`, chưa có các mốc thời gian. Thiếu cấu hình hợp lệ thì `configured=false`. Đổi mailbox/client ID hoặc mất khả năng giải mã yêu cầu kết nối lại. Khi access token còn dưới 60 giây, API thử refresh và xác minh Gmail; nếu refresh token hết hiệu lực thì `requires_reconnect=true`. Lỗi mạng/Google tạm thời trả `502`, không tự xóa kết nối.

Khi access token vẫn còn hạn, trạng thái phản ánh kết nối lưu tại backend, không gọi Google để xác minh việc thu hồi quyền trên từng request. Trạng thái `connected=true` không có nghĩa chức năng nhập CV đã triển khai.

## 3. Test trên Swagger

1. Mở **http://localhost:8000/docs**, đăng nhập HR Manager rồi **Authorize** bằng JWT.
2. Gọi `POST /api/v1/email-cv/oauth/start`.
3. Copy `authorization_url`, mở tab mới trong cùng trình duyệt, không dùng cửa sổ ẩn danh khác.
4. Đăng nhập đúng Gmail nhận CV và cấp quyền.
5. Google quay lại callback, hiển thị kết quả kết nối.
6. Quay lại Swagger, gọi `GET /api/v1/email-cv/connection`.

Không dùng `127.0.0.1` để gọi start nếu callback là `localhost`, vì cookie khác host. Nếu gọi từ frontend khác origin phải cấu hình CORS/credentials và gửi kèm cookie phù hợp. Luồng Swagger cùng host là cách thử ban đầu.

## 4. Lỗi và lưu ý vận hành

| HTTP | Trường hợp |
| --- | --- |
| 400 | State/cookie thiếu, không khớp, hết hạn hoặc dùng lại; từ chối cấp quyền; thiếu code. |
| 401 | API HR Manager thiếu JWT hợp lệ hoặc tài khoản không hoạt động. |
| 403 | Không phải HR Manager, hoặc HR Manager mất quyền trong lúc kết nối. |
| 409 | Sai Gmail, thiếu scope/offline token hoặc quyền Google cần cấp lại. |
| 502 | Google/network hoặc response token không hợp lệ. |
| 503 | Thiếu/sai cấu hình Gmail hoặc khóa mã hóa. |

Callback dùng JSON lỗi rút gọn `success=false, message`; lỗi trên API HR Manager dùng định dạng HTTP chung của backend. Response không chứa token/secret. Access logger ứng dụng che query callback; khi deploy cũng phải cấu hình proxy/load balancer không ghi query `code`/`state` vào log.

Google OAuth External ở Testing có thể cấp refresh token thời hạn ngắn (thường 7 ngày với quyền Gmail); khi hết hạn cần cấp quyền lại. Không coi token Testing là kết nối vĩnh viễn.

Tham khảo: [Google OAuth web-server flow](https://developers.google.com/identity/protocols/oauth2/web-server), [Gmail getProfile](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users/getProfile), [Google OAuth token expiration](https://developers.google.com/identity/protocols/oauth2#expiration). Xem lại [setup Gmail](setup-gmail.md).
# Trạng thái kết nối Gmail

- `GET /api/v1/email-cv/connection`: HR và HR Manager xem trạng thái; access token sắp hết hạn được BE tự gia hạn. Trả `configured`, `connected`, `requires_reconnect`, `mailbox`.
- `POST /api/v1/email-cv/oauth/start`: chỉ HR Manager được kết nối/cấp lại quyền. Lỗi mạng khi kiểm tra không đồng nghĩa token bị thu hồi.

