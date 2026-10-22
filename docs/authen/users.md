# API quản lý tài khoản nội bộ

Base URL: `/api/v1/users`. Mọi API yêu cầu token của Admin qua `Authorization: Bearer <token>`.

## Danh sách và chi tiết

`GET /api/v1/users/` nhận query parameters:

| Tham số | Mặc định / Quy tắc |
| --- | --- |
| `page` | 1; tối thiểu 1. |
| `page_size` | 20; từ 1 đến 100, giới hạn thêm bởi cấu hình server. |
| `search` | Tìm không phân biệt hoa thường trong username, fullname, email; tối đa 255 ký tự. |
| `role` | Một trong 5 role ATS; bỏ trống để lấy tất cả. |
| `is_active` | `true`/`false`; bỏ trống để lấy cả tài khoản hoạt động và bị khóa. |
| `sort_by` | `created_at` (mặc định), `updated_at`, `username`, `fullname`, `email`. |
| `sort_order` | `desc` mặc định hoặc `asc`. |

Ví dụ: `/api/v1/users/?page=1&page_size=10&role=hr&is_active=true&search=nguyen`.

Trả `200` với `success`, `data` và `pagination` gồm `total`, `page`, `page_size`, `skip`. `total` là tổng sau khi lọc, trước phân trang; trang vượt phạm vi trả danh sách rỗng nhưng giữ đúng tổng. Mặc định bỏ tài khoản đã xóa mềm. Các query OData của template (`$top`, `$skip`, `$filter`, `$orderby`) đã được thay bằng các tham số trên.

`GET /api/v1/users/{id}` trả thông tin user, kể cả tài khoản bị khóa. User không tồn tại hoặc đã xóa mềm trả `404`; UUID không hợp lệ trả `422`. Không trả password/hash.

## Cập nhật một phần

`PATCH /api/v1/users/{id}`:

```json
{
  "fullname": "Nguyen Van An",
  "role": "hiring_manager",
  "phone_number": null,
  "avatar_url": null
}
```

Chỉ nhận username, fullname, email, gender, role, phone_number, avatar_url. Username dài 5–15 ký tự, gồm chữ Latin/số/`_`/`-`/`.`; fullname dài 5–50 ký tự. Phone tối đa 15, avatar URL tối đa 512 ký tự. Email chuẩn hóa về chữ thường. Thay email sẽ đặt `is_verified=false`.

Chỉ cập nhật trường được gửi. `phone_number`/`avatar_url` có thể gửi `null` để xóa giá trị; các trường khác không nhận `null`. Body rỗng, password, is_active, deleted_at, is_verified hoặc trường ngoài danh sách trả `422`. Đổi username không sinh lại mật khẩu. Trùng email/username, kể cả khác hoa thường, trả `409`.

Trả `200` với `success=true`, `data` là UserDTO sau cập nhật.

## Khóa/mở khóa

`PATCH /api/v1/users/{id}/status`:

```json
{"is_active": false}
```

`false` để khóa, `true` để mở khóa; phải là boolean JSON, không phải chuỗi. Trả `200` với thông tin user. Khi bị khóa, đăng nhập và các request có kiểm tra JWT đều bị từ chối, kể cả token còn hạn. Mở khóa không thay mật khẩu; token cũ còn hạn có thể dùng lại. Không thể mở khóa tài khoản đã xóa mềm (`404`).

## Xóa tài khoản

`DELETE /api/v1/users/{id}` không cần body. Xóa hẳn bản ghi khỏi bảng `users`, không đánh dấu xóa mềm. API khóa/mở khóa vẫn dùng riêng cho trường hợp tạm ngưng truy cập.

Trả `200`:

```json
{"success": true, "message": "User deleted successfully."}
```

Sau khi xóa, tài khoản không đăng nhập được, token cũ không sử dụng được và GET/PATCH/DELETE tiếp theo trả `404`. Có thể cấp lại email/username bằng tài khoản mới với UUID mới. DELETE cũng cho phép xóa hẳn các bản ghi đã được đánh dấu xóa mềm trước đây.

Không tự xóa hồ sơ tuyển dụng liên quan. Nếu có khóa ngoại chặn xóa thì trả `409` và rollback, không dùng CASCADE để ép xóa dữ liệu nghiệp vụ. Các UUID người thực hiện không có khóa ngoại sẽ không tự được thay thế; việc truy vết người dùng đã xóa cần được xử lý tại module lưu lịch sử. Cột `deleted_at` cũ vẫn giữ trong schema để tương thích, DELETE không dùng cột này nữa.

## Bảo vệ tài khoản quản trị

- Admin không tự khóa, tự xóa hoặc tự hạ role của mình.
- Không cho thao tác làm mất Admin hoạt động cuối cùng.
- Backend kiểm tra lại quyền người thực hiện và trạng thái mục tiêu trong transaction. Trên PostgreSQL, các thao tác quản lý được tuần tự hóa bằng khóa bảng để tránh hai thao tác đồng thời làm sai điều kiện bảo vệ Admin.
- PUT template cũng được chuyển sang cùng cơ chế kiểm tra: cập nhật toàn bộ thông tin hồ sơ, không tự tạo user khi ID không tồn tại, không sửa password/status qua PUT.

## Mã lỗi

| HTTP | Ý nghĩa |
| --- | --- |
| 401 | Chưa đăng nhập/token sai hoặc tài khoản không còn hoạt động. |
| 403 | Không có quyền Admin. |
| 404 | User đích không tồn tại hoặc đã xóa mềm. |
| 409 | Trùng danh tính hoặc vi phạm quy tắc bảo vệ Admin. |
| 422 | UUID/body/query không hợp lệ. |

Thử trên Swagger: login Admin → **Authorize** → gọi API. Ví dụ request có tại `http/users.http`. Tạo tài khoản xem [create-user.md](create-user.md); đổi mật khẩu cá nhân xem [api.md](api.md).
