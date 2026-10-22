# Tổng hợp API xác thực và quản lý tài khoản ATS

Base URL: `http://localhost:8000/api/v1` khi chạy local với port 8000. Các đường dẫn bên dưới đều tính từ `/api/v1`.

## 1. Danh sách API đã triển khai

| Method | Endpoint | Chức năng | Quyền | Thành công |
| --- | --- | --- | --- | --- |
| POST | `/auth/login` | Đăng nhập, cấp access token | Công khai | 200 |
| GET | `/auth/me` | Xem tài khoản của mình | Đã đăng nhập | 200 |
| POST | `/auth/change-password` | Đổi mật khẩu của mình | Đã đăng nhập | 200 |
| POST | `/users/` | Admin tạo tài khoản | Admin | 201 |
| GET | `/users/` | Danh sách, tìm kiếm, lọc, phân trang | Admin | 200 |
| GET | `/users/{id}` | Chi tiết tài khoản | Admin | 200 |
| PUT | `/users/{id}` | Thay toàn bộ thông tin hồ sơ | Admin | 200 |
| PATCH | `/users/{id}` | Sửa một phần thông tin/role | Admin | 200 |
| PATCH | `/users/{id}/status` | Khóa/mở khóa | Admin | 200 |
| DELETE | `/users/{id}` | Xóa hẳn tài khoản khỏi bảng users | Admin | 200 |

`{id}` là UUID. Swagger hiện đặt tên path parameter là `id_`; đây là cùng mã tài khoản.

## 2. Xác thực và quy ước chung

Các API được bảo vệ nhận header:

```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

Trong Swagger: login → sao chép `data.access_token` → **Authorize** → dán vào **BearerAuth**, không thêm chữ `Bearer` trong ô nhập.

Backend kiểm tra chữ ký JWT, hạn dùng và tài khoản trong database trên mỗi request được bảo vệ. Role trong database quyết định quyền hiện tại. User bị khóa hoặc không còn tồn tại không được sử dụng token, dù token chưa hết hạn. Các API `/users` chỉ dành cho Admin; `/auth/me` và đổi mật khẩu dành cho mọi role nội bộ.

| Role gửi trong JSON | Vai trò |
| --- | --- |
| `admin` | Quản trị hệ thống |
| `hr_manager` | Trưởng bộ phận tuyển dụng |
| `hr` | Nhân viên tuyển dụng |
| `hiring_manager` | Quản lý bộ phận có nhu cầu tuyển |
| `technical_interviewer` | Người phỏng vấn kỹ thuật |

Candidate chỉ gửi CV qua email, không có tài khoản đăng nhập. Không có role template `user`.

### Dữ liệu user trả về

Các API trả một user dùng cấu trúc `{"success": true, "data": <UserDTO>}`. Ví dụ UserDTO:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "username": "hrstaff01",
  "fullname": "Nguyen Van An",
  "email": "an@example.com",
  "gender": "male",
  "role": "hr",
  "is_active": true,
  "is_verified": false,
  "avatar_url": null,
  "phone_number": null,
  "created_at": "2026-10-21T08:00:00Z",
  "updated_at": "2026-10-21T08:00:00Z"
}
```

Response không chứa password hoặc hash. `is_active` là quyền hoạt động; `is_verified` ghi nhận xác minh email. Hiện login chưa yêu cầu `is_verified=true`.

## 3. POST /auth/login — Đăng nhập

```json
{
  "email": "an@example.com",
  "password": "hrstaff01123456"
}
```

Email đối chiếu không phân biệt hoa thường; mật khẩu giữ nguyên ký tự. Thành công:

```json
{
  "success": true,
  "data": {
    "access_token": "<JWT>",
    "token_type": "bearer",
    "expires_in": 3600,
    "user": {"id": "<UUID>", "username": "hrstaff01", "role": "hr"}
  }
}
```

`user` thực tế gồm đầy đủ trường UserDTO ở mục 2. Token mặc định hết hạn sau 60 phút, có thể cấu hình bằng `AUTH__ACCESS_TOKEN_EXPIRE_MINUTES`. Khóa ký đặt trong `AUTH__SECRET_KEY`, tối thiểu 32 byte UTF-8; không gửi cho client.

Sai mật khẩu, không tìm thấy user, bị khóa hoặc đã xóa trả `401` với cùng thông báo chung. Input không hợp lệ trả `422`; thiếu cấu hình ký JWT trả `503`.

## 4. GET /auth/me — Tài khoản hiện tại

Không có body hoặc user ID. Gửi Bearer token, nhận `200` với `success=true` và `data` là UserDTO của người đang gọi, đọc từ database.

## 5. POST /auth/change-password — Đổi mật khẩu

```json
{
  "current_password": "hrstaff01123456",
  "new_password": "MyNewPassword2026!",
  "confirm_password": "MyNewPassword2026!"
}
```

- Mật khẩu mới tối thiểu 8 ký tự, tối đa 72 byte UTF-8, không chỉ chứa khoảng trắng.
- Phải khác mật khẩu hiện tại và khớp xác nhận. Mật khẩu hiện tại cũng giới hạn 72 byte UTF-8.
- Không gửi user ID/email/role; chỉ đổi mật khẩu của người mang token.
- Kiểm tra bằng bcrypt, lưu hash mới; không thay thông tin hoặc quyền.
- Không bắt buộc đổi mật khẩu sau khi được cấp tài khoản.

Thành công trả `200`:

```json
{"success": true, "message": "Password changed successfully."}
```

Sai mật khẩu hiện tại trả `400`; body sai quy tắc trả `422`. Thay đổi tài khoản/mật khẩu trong lúc xử lý có thể trả `401` để tránh ghi đè thao tác đồng thời.

Sau khi đổi, đăng nhập phải dùng mật khẩu mới. Token đã cấp vẫn dùng được đến hết hạn nếu tài khoản còn hoạt động; chưa có thu hồi token khi đổi mật khẩu.

## 6. POST /users/ — Tạo tài khoản

```json
{
  "username": "hrstaff01",
  "fullname": "Nguyen Van An",
  "email": "an@example.com",
  "gender": "male",
  "role": "hr",
  "phone_number": "0123456789",
  "avatar_url": null
}
```

| Trường | Quy tắc |
| --- | --- |
| `username` | Bắt buộc, 5–15 ký tự; chữ Latin, số, `_`, `-`, `.`. |
| `fullname` | Bắt buộc, 5–50 ký tự. |
| `email` | Bắt buộc, đúng định dạng; bỏ khoảng trắng đầu/cuối và chuyển chữ thường. |
| `gender` | Bắt buộc, `male` hoặc `female` theo schema hiện tại. |
| `role` | Bắt buộc, một trong 5 role ở mục 2. |
| `phone_number` | Tùy chọn, tối đa 15 ký tự, có thể null. |
| `avatar_url` | Tùy chọn, có thể null; cột database tối đa 512 ký tự. |

Không gửi `password`. Backend tự đặt mật khẩu bằng **username đã chuẩn hóa + `123456`**; ví dụ `hrstaff01` → `hrstaff01123456`. Chỉ lưu hash bcrypt, không trả mật khẩu trong response.

Thành công trả `201` với `data` là UserDTO. Trùng email/username, kể cả khác hoa thường, trả `409`. Body không hợp lệ hoặc gửi thêm password trả `422`.

## 7. GET /users/ — Danh sách tài khoản

Ví dụ:

```http
GET /api/v1/users/?page=1&page_size=10&role=hr&is_active=true&search=nguyen
```

| Query | Mặc định / Quy tắc |
| --- | --- |
| `page` | 1; tối thiểu 1. |
| `page_size` | 20; từ 1 đến 100, giới hạn thêm bởi cấu hình server. |
| `search` | Tìm không phân biệt hoa thường trong username, fullname, email; tối đa 255 ký tự. |
| `role` | Lọc một trong 5 role; bỏ trống lấy tất cả. |
| `is_active` | `true`/`false`; bỏ trống lấy cả hoạt động và bị khóa. |
| `sort_by` | `created_at` mặc định; hoặc `updated_at`, `username`, `fullname`, `email`. |
| `sort_order` | `desc` mặc định hoặc `asc`. |

Response `200`:

```json
{
  "success": true,
  "data": [],
  "pagination": {"total": 0, "page": 1, "page_size": 10, "skip": 0}
}
```

Mỗi phần tử `data` là UserDTO. `total` tính sau khi lọc, trước phân trang. Trang vượt phạm vi trả mảng rỗng nhưng giữ tổng đúng. Bản ghi từng bị đánh dấu xóa mềm theo cơ chế cũ không hiển thị. Query sai trả `422`.

Các tham số OData template (`$top`, `$skip`, `$filter`, `$orderby`) đã được thay bằng query trên.

## 8. GET /users/{id} — Chi tiết tài khoản

Không cần body. Trả `200` với UserDTO, bao gồm tài khoản bị khóa. Không tồn tại hoặc bị đánh dấu xóa mềm theo cơ chế cũ trả `404`; ID sai UUID trả `422`.

## 9. PUT /users/{id} — Thay toàn bộ thông tin hồ sơ

Body cùng cấu trúc tạo user ở mục 6; phải gửi đủ username, fullname, email, gender, role. Các trường tùy chọn bị bỏ qua sẽ được đặt về null.

Trả `200` với UserDTO sau cập nhật. Không tự tạo tài khoản nếu ID không tồn tại. Không nhận password/is_active; dùng API đổi mật khẩu và `/status` tương ứng. Áp dụng kiểm tra trùng danh tính và bảo vệ Admin như PATCH.

## 10. PATCH /users/{id} — Sửa một phần

```json
{
  "fullname": "Nguyen Van An Updated",
  "role": "hiring_manager",
  "phone_number": null,
  "avatar_url": null
}
```

- Chỉ nhận username, fullname, email, gender, role, phone_number, avatar_url.
- Chỉ thay trường được gửi. Phone/avatar có thể null để xóa giá trị; trường khác không nhận null. Body rỗng trả `422`.
- Quy tắc username/fullname/email/role như tạo user; avatar tối đa 512 ký tự.
- Email thay đổi đặt `is_verified=false`.
- Không thay mật khẩu khi đổi username.
- Không gửi password, is_active, is_verified, deleted_at hoặc trường khác.

Trả `200` với UserDTO; trùng email/username trả `409`.

## 11. PATCH /users/{id}/status — Khóa/mở khóa

Khóa:

```json
{"is_active": false}
```

Mở khóa:

```json
{"is_active": true}
```

Phải dùng boolean JSON, không dùng chuỗi `"false"`/`"true"`. Không nhận trường khác. Trả `200` với UserDTO.

Khóa không xóa bản ghi hoặc thay mật khẩu. Tài khoản bị khóa không đăng nhập hay gọi API được bảo vệ; mở lại thì token cũ còn hạn có thể dùng lại. Bản ghi xóa mềm từ cơ chế cũ không được mở qua API này (`404`).

## 12. DELETE /users/{id} — Xóa hẳn tài khoản

Không có body. **Xóa bản ghi khỏi bảng `users`, không xóa mềm.** Trả `200`:

```json
{"success": true, "message": "User deleted successfully."}
```

- Tài khoản bị xóa không đăng nhập hoặc sử dụng token cũ được nữa.
- GET/PATCH/DELETE lần nữa với ID đó trả `404`.
- Có thể cấp lại email/username với tài khoản mới và UUID mới.
- DELETE cũng cho phép xóa hẳn bản ghi từng bị đánh dấu xóa mềm.
- Không tự xóa hồ sơ tuyển dụng liên quan. Nếu khóa ngoại chặn xóa, trả `409` và rollback; không ép CASCADE.
- Các UUID người thực hiện không có khóa ngoại không tự được cập nhật; truy vết người đã xóa cần do module lịch sử xử lý. Cột `deleted_at` cũ vẫn trong schema để tương thích, DELETE không dùng để đánh dấu nữa.

## 13. Bảo vệ Admin và mã lỗi

Admin không tự khóa, tự xóa hoặc tự hạ role. Không cho thao tác làm mất Admin hoạt động cuối cùng. Các thao tác quản lý kiểm tra lại tài khoản trong transaction; trên PostgreSQL được tuần tự hóa bằng khóa bảng.

| HTTP | Ý nghĩa |
| --- | --- |
| 400 | Sai mật khẩu hiện tại khi đổi mật khẩu. |
| 401 | Thiếu/sai/hết hạn token; tài khoản không tồn tại, bị khóa hoặc đã xóa; login sai thông tin. |
| 403 | Không có quyền Admin. |
| 404 | User đích không tồn tại hoặc bản ghi xóa mềm cũ bị ẩn với GET/PATCH/status. |
| 409 | Trùng danh tính, vi phạm bảo vệ Admin hoặc khóa ngoại chặn xóa. |
| 422 | Body/query/UUID không hợp lệ. |
| 503 | Chưa cấu hình khóa ký JWT hợp lệ. |

Lỗi theo định dạng problem details chung của backend; auth không phản hồi giá trị mật khẩu đã nhập. API cũng chịu giới hạn tần suất chung nếu middleware được bật. Dùng HTTPS khi triển khai thực tế.

## 14. Phạm vi hiện tại và tài liệu liên quan

Chưa triển khai reset/quên mật khẩu, xác minh email, refresh token, logout/thu hồi token, phục hồi tài khoản. API CV vẫn giữ nguyên; dependency JWT hiện áp dụng cho nhóm auth/users. Trang SQLAdmin `/admin` của template đã được gỡ.

Khởi tạo Admin đầu tiên bằng terminal, không phải API:

```powershell
uv run python scripts/create_admin.py
```

Xem [khởi tạo Admin](../overview/bootstrap-admin.md), [cấu hình login](login.md), [tạo user](create-user.md), [quản lý user](users.md). Request mẫu tại `http/auth.http` và `http/users.http`. Không có thay đổi API/code/database trong lần tổng hợp tài liệu này.
