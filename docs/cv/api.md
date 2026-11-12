# API — Module Ứng viên

## Base URL

```
/candidates
```

## Endpoints

### GET /candidates

**Mô tả:** Lấy danh sách ứng viên (hỗ trợ OData filter/sort).

**Query params:**

| Param | Kiểu | Mô tả |
|---|---|---|
| `$filter` | string | Điều kiện lọc theo OData |
| `$orderby` | string | Sắp xếp |
| `$top` | int | Số bản ghi tối đa |
| `$skip` | int | Bỏ qua n bản ghi đầu |

**Response:**
```json
{
  "items": [],
  "total": 0
}
```

---

### GET /candidates/{id}

**Mô tả:** Lấy thông tin chi tiết một ứng viên.

**Response:**
```json
{
  "id": "uuid",
  "full_name": "string",
  "email": "string"
}
```

**Lỗi có thể gặp:**

| HTTP Code | Mô tả |
|---|---|
| 404 | Không tìm thấy ứng viên |

---

### POST /candidates

**Mô tả:** Tạo hồ sơ ứng viên mới.

**Request:**
```json
{
}
```

**Response:** `201 Created`

---

### PATCH /candidates/{id}

**Mô tả:** Cập nhật một phần thông tin ứng viên (chỉ trường được gửi; `null` xóa trường optional).

Chi tiết request/response và mã lỗi: [partial-update.md](./partial-update.md).

---

### PATCH /cvs/{id}

**Mô tả:** Cập nhật một phần CV: metadata, `candidate` nested, và các section (`work_experiences`, `educations`, `projects`, `certificates`, `skills`, `languages`).

Chi tiết: [partial-update.md](./partial-update.md).

### PATCH /cvs/{id}/note

**Mô tả:** Ghi chú nội bộ HR (text dài, cột `note`).

Chi tiết: [partial-update.md](./partial-update.md).

---

### DELETE /candidates/{id}

**Mô tả:** Xóa hồ sơ ứng viên.

**Response:** `204 No Content`
