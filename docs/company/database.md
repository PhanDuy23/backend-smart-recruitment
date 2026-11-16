# Hồ sơ công ty

Bảng `company_profile` lưu thông tin dùng chung cho JD, PDF và mẫu email. Hiện khởi tạo một bản ghi demo TalentBridge; chưa thêm API hoặc tích hợp vào luồng gửi thư. Thông tin cá nhân HR lấy từ tài khoản HR, không lưu ở đây.

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| id | UUID, PK | Mã công ty |
| name | VARCHAR(255), NOT NULL | Tên công ty |
| website | VARCHAR(500), nullable | Website |
| address | TEXT, nullable | Địa chỉ |
| phone | VARCHAR(30), nullable | Điện thoại |
| email | VARCHAR(255), nullable | Email liên hệ |
| established_date | DATE, nullable | Ngày thành lập |
| description | TEXT, nullable | Giới thiệu công ty |
| logo_url | TEXT, nullable | Đường dẫn logo |
| email_signature | TEXT, nullable | Chữ ký công ty dạng văn bản |
| created_at | TIMESTAMPTZ | Ngày tạo |
| updated_at | TIMESTAMPTZ | Ngày cập nhật; ORM cập nhật khi sửa |

Migration: `c72a61d48f90`, nối sau `ebea19f16b69`. Chạy `python -m alembic upgrade head`.

Dữ liệu demo: Công ty TNHH Công nghệ TalentBridge, thành lập 15/06/2020; website `https://talentbridge.example`; địa chỉ Tầng 5, Tòa nhà TalentBridge, 128 Đường Công Nghệ, phường Cầu Giấy, Hà Nội; điện thoại `024 0000 0123`. Tên/địa chỉ/điện thoại/website là giả lập; email `hoanghaothien000@gmail.com` là hộp thư tuyển dụng đang dùng. Logo để trống. Migration không thay đổi cấu hình Gmail hoặc gửi email.

Chưa có khóa ngoại sang JD/CV và chưa áp đặt ràng buộc chỉ một công ty. Downgrade xóa bảng cùng dữ liệu, chỉ dùng khi chủ động hoàn tác.
