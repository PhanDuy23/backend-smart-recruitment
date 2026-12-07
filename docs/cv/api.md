# API — Module Ứng viên

## Base URL

```
/candidates
```

## Endpoints

### GET /cvs/{id}

**Mô tả:** Lấy **chi tiết đầy đủ** một CV (`CvDetailDTO`): metadata (gồm `note`, `interview_schedule`, `status`, …), ứng viên, danh sách file, kinh nghiệm, học vấn, dự án, chứng chỉ, kỹ năng, ngôn ngữ, enrichment (`experience_stats`, `proven_skills`, `red_flags`), và **chấm điểm** (`final_score`, `score` breakdown JSON khi đã chấm).

**Chấm điểm:** `final_score` / `score` được ghi sau extract `COMPLETED` (xem [05-scoring-api.md](../socring/05-scoring-api.md)). Client **không** ghi đè qua partial update.

**Quyền:** `require_session_viewer`.

**Response `200`:** `data` là `CvDetailDTO` (cùng cấu trúc với `POST /cvs/filter` khi `expand=full`).

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV không tồn tại hoặc đã xóa mềm |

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

### PATCH /cvs/{id}/interview-schedule

**Mô tả:** Cập nhật lịch phỏng vấn (cột `interview_schedule`, tối đa 2 000 ký tự). Body bắt buộc có key `interview_schedule` (`string` hoặc `null` để xóa).

Chi tiết: [partial-update.md](./partial-update.md).

### PATCH /cvs/{id}/status

**Mô tả:** Cập nhật trạng thái CV (`cvs.status`: vòng đời + đạt/trượt vòng CV / phỏng vấn).

Chi tiết: [partial-update.md](./partial-update.md).

### GET /cvs/{id}/file

**Mô tả:** Tải file CV gốc theo **`cv_id`** (UUID). Trả file **chính** (`is_primary`) hoặc file đầu tiên trong `cv_files`; nội dung lấy từ S3 (`file_path`).

**Quyền:** `require_session_viewer` (HR / HR Manager / Hiring Manager).

**Response:** binary PDF/DOCX/…; header `Content-Disposition: inline`.

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV không tồn tại hoặc không có file đính kèm |
| 413 / 503 | Lỗi đọc S3 (dung lượng, cấu hình AWS) |

---

### DELETE /candidates/{id}

**Mô tả:** Xóa hồ sơ ứng viên.

**Response:** `204 No Content`
