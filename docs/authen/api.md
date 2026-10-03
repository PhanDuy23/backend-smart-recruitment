# API — Module Xác thực

## Base URL

```
/auth
```

## Endpoints

### POST /auth/login

**Mô tả:** Đăng nhập, trả về access token và refresh token.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "string"
}
```

**Response:**
```json
{
  "access_token": "string",
  "refresh_token": "string",
  "token_type": "bearer"
}
```

**Lỗi có thể gặp:**

| HTTP Code | Mô tả |
|---|---|
| 400 | Dữ liệu đầu vào không hợp lệ |
| 401 | Sai email hoặc mật khẩu |

---

### POST /auth/refresh

**Mô tả:** Làm mới access token bằng refresh token.

**Request:**
```json
{
  "refresh_token": "string"
}
```

**Response:**
```json
{
  "access_token": "string",
  "token_type": "bearer"
}
```

**Lỗi có thể gặp:**

| HTTP Code | Mô tả |
|---|---|
| 401 | Refresh token không hợp lệ hoặc đã hết hạn |

---

### POST /auth/logout

**Mô tả:** Đăng xuất, thu hồi token hiện tại.

**Headers:** `Authorization: Bearer <access_token>`

**Response:** `204 No Content`
