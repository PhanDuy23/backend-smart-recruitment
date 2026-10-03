# Nghiệp vụ — Module Xác thực

## Tổng quan

<!-- Mô tả vai trò của module xác thực trong hệ thống -->

## Phân quyền

<!-- Mô tả các role và quyền hạn -->

| Role | Mô tả |
|---|---|
| `admin` | Quản trị viên hệ thống |
| `recruiter` | Nhà tuyển dụng |
| `candidate` | Ứng viên |

## Use Cases

### UC-AUTH-01: Đăng nhập

**Actor:** Người dùng  
**Mô tả:** <!-- Mô tả use case -->  
**Luồng chính:**
1. Người dùng nhập email và mật khẩu
2. Hệ thống xác thực thông tin
3. Hệ thống trả về access token và refresh token

**Luồng ngoại lệ:**
- Sai email hoặc mật khẩu → trả về lỗi 401

---

### UC-AUTH-02: Làm mới token

**Actor:** Người dùng  
**Mô tả:** <!-- Mô tả use case -->  
**Luồng chính:**
1. Người dùng gửi refresh token
2. Hệ thống xác thực refresh token
3. Hệ thống trả về access token mới

**Luồng ngoại lệ:**
- Refresh token hết hạn hoặc không hợp lệ → trả về lỗi 401

---

### UC-AUTH-03: Đăng xuất

**Actor:** Người dùng  
**Mô tả:** <!-- Mô tả use case -->  
**Luồng chính:**
1. Người dùng gửi yêu cầu đăng xuất
2. Hệ thống thu hồi token
