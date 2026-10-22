# Đăng nhập tài khoản nội bộ

`POST /api/v1/auth/login` dùng chung cho các tài khoản nội bộ, bao gồm Admin được tạo bằng `uv run python scripts/create_admin.py`.

## Cấu hình

Chạy `uv sync` để cài dependency theo `uv.lock`. Đặt trong `.env`:

```dotenv
AUTH__SECRET_KEY=<khóa bí mật ngẫu nhiên, ít nhất 32 byte UTF-8>
AUTH__ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Có thể tạo khóa bằng `uv run python -c "import secrets; print(secrets.token_urlsafe(48))"`, rồi lưu riêng vào `.env` hoặc secret của môi trường triển khai. Giữ khóa ổn định giữa các lần khởi động và giữa các instance; không commit khóa thật. Thiếu khóa hợp lệ thì API trả `503`.

## Request và response

```json
{"email": "admin@example.com", "password": "mat-khau-da-tao"}
```

Thành công trả `200`, theo cấu trúc:

```json
{
  "success": true,
  "data": {
    "access_token": "<JWT>",
    "token_type": "bearer",
    "expires_in": 3600,
    "user": {"id": "<UUID>", "email": "admin@example.com", "role": "admin"}
  }
}
```

`user` thực tế bao gồm các trường công khai của `UserDTO`, không chứa password/hash. Email được đối chiếu không phân biệt hoa thường, mật khẩu giữ nguyên ký tự. Trường hợp có nhiều email cũ chỉ khác hoa thường bị từ chối để tránh chọn nhầm tài khoản.

- `401`: sai thông tin, tài khoản không tồn tại, bị khóa hoặc đã xóa; dùng cùng thông báo chung.
- `422`: email/mật khẩu không đúng định dạng, thiếu trường; không phản hồi lại mật khẩu đã nhập.
- `503`: chưa cấu hình khóa ký JWT hợp lệ.

JWT dùng HS256, chứa `sub`, `role`, `iat`, `exp`, `jti`, `token_type`, `iss=smart-recruitment`, `aud=smart-recruitment-api`. Khi kiểm tra token ở bước sau phải cố định thuật toán và kiểm tra issuer, audience, hạn dùng cùng trạng thái tài khoản trong database.

Không yêu cầu `is_verified=true` ở bước này vì Admin khởi tạo chưa qua xác minh email. Frontend dùng thông tin role để chọn màn hình. `/auth/me` và `/auth/change-password` đã triển khai, xem [api.md](api.md). Refresh/logout chưa được triển khai. Khi triển khai thực tế, gửi thông tin đăng nhập qua HTTPS.

## Xác thực và quyền Admin

Tất cả endpoint thuộc `/api/v1/users/` yêu cầu Bearer token và tài khoản hiện có role `ADMIN`. Login vẫn công khai để người dùng lấy token. Chưa áp dụng cơ chế này cho API CV. Trang SQLAdmin `/admin` của template đã được gỡ.

Backend kiểm tra chữ ký HS256, issuer, audience, hạn dùng và loại access token; sau đó đọc tài khoản từ database trên mỗi request. Tài khoản không tồn tại, bị khóa hoặc đã xóa nhận `401`. Người dùng còn hoạt động nhưng không phải Admin nhận `403`. Quyền lấy từ database, nên token có role cũ không giữ lại quyền Admin sau khi tài khoản bị hạ quyền.

Trong Swagger: gọi login → sao chép `data.access_token` → nhấn **Authorize** → dán token vào **BearerAuth** (không thêm tiền tố `Bearer`) → gọi API users. Request thực tế gửi header `Authorization: Bearer <token>`. Không có token hoặc token không hợp lệ trả `401` với `WWW-Authenticate: Bearer`.
