# Upload CV

## Tổng quan

Endpoint nhận một file CV (PDF, DOC, DOCX) từ frontend, tạo các bản ghi placeholder
cho `candidate`, `cv`, `cv_file`, ghi file ra disk, rồi trả về response ngay — không
chờ quá trình extract. Quá trình extract thông tin từ file xảy ra bất đồng bộ ở
background.

---

## Endpoint

```
POST /api/v1/cvs/upload
```

| Thuộc tính | Giá trị |
|---|---|
| Method | `POST` |
| Content-Type | `multipart/form-data` |
| Auth | Không (sẽ thêm sau khi có auth middleware) |
| Status thành công | `201 Created` |

---

## Request

### Query parameters

| Tên | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `tenant_id` | `UUID` | ✅ | ID của tenant hiện tại |

### Body — multipart/form-data

| Field | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `file` | `File` | ✅ | File CV cần upload |

### Ràng buộc file

| Ràng buộc | Giá trị |
|---|---|
| Định dạng cho phép | `.pdf`, `.doc`, `.docx` |
| MIME type cho phép | `application/pdf`, `application/msword`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| Kích thước tối đa | 10 MB (có thể override qua `UPLOAD__MAX_FILE_SIZE_MB` trong `.env`) |

---

## Response

### 201 — Thành công

```json
{
  "success": true,
  "data": {
    "candidate_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "cv_id": "7b9e8f12-3c41-4d8a-a1b2-9f0e3c5d7e8a",
    "cv_file": {
      "id": "1a2b3c4d-5e6f-7890-abcd-ef1234567890",
      "cv_id": "7b9e8f12-3c41-4d8a-a1b2-9f0e3c5d7e8a",
      "tenant_id": "9d8c7b6a-5f4e-3d2c-1b0a-987654321000",
      "file_name": "nguyen_van_a.pdf",
      "file_path": "uploads/7b9e8f12-3c41-4d8a-a1b2-9f0e3c5d7e8a/1a2b3c4d-5e6f-7890-abcd-ef1234567890.pdf",
      "file_type": "pdf",
      "file_size": 204800,
      "processing_status": "pending",
      "is_primary": true,
      "created_at": 1728123456.789,
      "updated_at": 1728123456.789
    }
  }
}
```

### 400 — Lỗi chung

```json
{
  "detail": "..."
}
```

### 413 — File quá lớn

```json
{
  "detail": "File size 11,534,336 bytes exceeds the 10 MB limit."
}
```

### 415 — Định dạng không hỗ trợ

```json
{
  "detail": "Unsupported file type \".xlsx\". Allowed: .pdf, .doc, .docx"
}
```

---

## Luồng xử lý

```
Frontend gửi file
      │
      ▼
[Presentation — upload.py]
  Đọc bytes từ UploadFile
  Build UploadCvFileCommand
      │
      ▼
[Application — UploadCvFileHandler.handle()]
  1. Validate extension (.pdf / .doc / .docx)
     └─ Err(ValueError) nếu không hợp lệ
  2. Validate file size (≤ max_file_size_bytes)
     └─ Err(ValueError) nếu vượt quá
  3. INSERT candidates
     full_name = tên file (placeholder, sẽ update sau khi extract)
  4. INSERT cvs
     title = tên file, candidate_id = candidate.id, status = DRAFT
  5. Generate UUID cho cv_file → dùng làm tên file trên disk
  6. mkdir uploads/<cv.id>/
     Write bytes → uploads/<cv.id>/<file_uuid>.ext
     └─ Err(OSError) nếu ghi disk thất bại
  7. INSERT cv_files
     cv_id = cv.id, file_path = đường dẫn thực
     └─ Xóa file disk nếu INSERT thất bại
  8. Return Ok(UploadCvFileResult)
      │
      ▼
[Presentation — map error → HTTP status]
  ValueError "Unsupported file type" → 415
  ValueError "exceeds"               → 413
  Lỗi khác                           → 400
      │
      ▼
[Response 201]
  data_response(UploadCvFileResponseDTO)
```

---

## Lưu trữ file

File được lưu theo cấu trúc:

```
<upload_dir>/
└── <cv_id>/
    └── <cv_file_id>.<ext>
```

Ví dụ:
```
uploads/
└── 7b9e8f12-3c41-4d8a-a1b2-9f0e3c5d7e8a/
    └── 1a2b3c4d-5e6f-7890-abcd-ef1234567890.pdf
```

Upload directory mặc định là `./uploads`, có thể override qua `.env`:
```
UPLOAD__UPLOAD_DIR=./uploads
UPLOAD__MAX_FILE_SIZE_MB=10
```

---

## Trạng thái sau upload

| Bảng | Trường | Giá trị sau upload | Sau extract |
|---|---|---|---|
| `candidates` | `full_name` | Tên file (placeholder) | Tên thật từ CV |
| `candidates` | `email`, `phone_number`, ... | `null` | Điền sau khi extract |
| `cvs` | `title` | Tên file (placeholder) | Tiêu đề thật |
| `cvs` | `status` | `draft` | Giữ nguyên hoặc `active` |
| `cvs` | `processing_status` | `pending` | `completed` hoặc `failed` |
| `cv_files` | `processing_status` | `pending` | `completed` hoặc `failed` |
| `cv_files` | `extracted_text` | `null` | Text trích xuất từ file |

---

## Các bảng được tạo

Một lần upload tạo ra **3 bản ghi**:

```
candidates (1 row)
    └── candidate_id ──► cvs (1 row)
                              └── cv_id ──► cv_files (1 row)
```

`candidate_id` và `cv_id` được trả về trong response để frontend có thể theo dõi
tiến trình extract và update thông tin sau này.

---

## File liên quan

| Loại | Đường dẫn |
|---|---|
| Endpoint | `src/modules/cv/presentation/api/upload.py` |
| Use case | `src/modules/cv/application/use_cases/upload_cv_file.py` |
| DTOs | `src/modules/cv/presentation/dtos/upload.py` |
| Constants | `src/modules/cv/domain/constants.py` |
| Endpoint paths | `src/modules/cv/presentation/endpoints.py` |
| Config | `src/core/config.py` — `UploadConfig` |
| Entities | `src/modules/cv/domain/entities/candidate.py` |
| | `src/modules/cv/domain/entities/cv.py` |
| | `src/modules/cv/domain/entities/cv_file.py` |

---

## HTTP file test

```http
### Upload CV
POST http://localhost:8000/api/v1/cvs/upload?tenant_id=9d8c7b6a-5f4e-3d2c-1b0a-987654321000
Content-Type: multipart/form-data; boundary=----FormBoundary

------FormBoundary
Content-Disposition: form-data; name="file"; filename="nguyen_van_a.pdf"
Content-Type: application/pdf

< ./path/to/nguyen_van_a.pdf
------FormBoundary--
```
