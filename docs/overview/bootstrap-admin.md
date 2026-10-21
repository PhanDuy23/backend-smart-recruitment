# Khởi tạo Admin đầu tiên

Chạy trong thư mục `backend-smart-recruitment` bằng terminal tương tác:

```powershell
uv run python scripts/create_admin.py
```

Nhập email, username (5–15 ký tự), họ tên (5–50 ký tự), giới tính (`male`/`female` theo schema hiện tại), mật khẩu và xác nhận mật khẩu. Mật khẩu được nhập ẩn, tối thiểu 8 ký tự và tối đa 72 byte UTF-8; không truyền qua tham số dòng lệnh hoặc lưu trong source code.

Lệnh dùng `DATABASE__URL` từ môi trường hoặc file `.env` của backend. Database phải có bảng `users` theo schema hiện tại; lệnh không tự tạo bảng hay chạy migration.

Tài khoản được lưu trong `users`, role `ADMIN`, `is_active=true`, `is_verified=false`; mật khẩu được hash bằng bcrypt. Việc tạo bằng terminal không xác minh quyền sở hữu email.

Lệnh chỉ dành cho khởi tạo lần đầu. Nếu đã có Admin (kể cả bị khóa hoặc xóa mềm), hoặc email/username đã tồn tại, lệnh dừng mà không sửa tài khoản. Các lần khởi tạo đồng thời được tuần tự hóa trong transaction trên PostgreSQL/SQLite.

Không chạy lệnh này mỗi lần backend khởi động. Chức năng đăng nhập, cấp token và quản lý tài khoản qua website được triển khai riêng; tạo Admin không đồng nghĩa đã có API đăng nhập.
