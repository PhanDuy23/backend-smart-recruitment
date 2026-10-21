# Admin cấp tài khoản nội bộ

Đăng nhập Admin, sao chép `access_token`, nhấn **Authorize** trong Swagger rồi gọi `POST /api/v1/users/`:

```json
{
  "username": "hrstaff01",
  "fullname": "Nguyen Van An",
  "email": "an@example.com",
  "gender": "male",
  "role": "hr"
}
```

Các role: `admin`, `hr_manager`, `hr`, `hiring_manager`, `technical_interviewer`. Không có Candidate hoặc role template `user`.

Username dài 5–15 ký tự, gồm chữ cái Latin, số, `_`, `-`, `.`; họ tên dài 5–50 ký tự. Có thể thêm `phone_number` và `avatar_url`. Email được bỏ khoảng trắng đầu/cuối và chuyển chữ thường. Email/username không được trùng, kể cả khác hoa thường hoặc tài khoản cũ đã khóa/xóa mềm.

Không gửi `password`. Backend đặt mật khẩu ban đầu bằng username đã chuẩn hóa cộng `123456`. Ví dụ trên đăng nhập bằng `hrstaff01123456`. Database chỉ lưu hash bcrypt; response không chứa mật khẩu/hash. Không bắt buộc đổi mật khẩu; user có thể chủ động đổi qua `POST /api/v1/auth/change-password`, xem [api.md](api.md). Quy tắc mật khẩu ban đầu áp dụng khi tạo, không tự đặt lại khi sửa username.

- `201`: tạo thành công, trả `success` và `data` chứa thông tin user.
- `401`: token thiếu/sai/hết hạn hoặc tài khoản không còn hoạt động.
- `403`: người gọi không phải Admin.
- `409`: email hoặc username đã tồn tại.
- `422`: dữ liệu không hợp lệ; gửi trường `password` cũng bị từ chối.

Migration `e14b7d92a610` bổ sung bộ role ATS và các chỉ mục duy nhất không phân biệt hoa thường. Chạy `uv run alembic upgrade head` cho môi trường khác, rồi khởi động lại backend. Nếu còn tài khoản role `USER` hoặc danh tính trùng hoa thường, migration dừng để xử lý rõ ràng, không tự gán role hay xóa dữ liệu.
