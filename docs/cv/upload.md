# Upload CV

Cập nhật: 06/11/2026.

## Tổng quan

`POST /api/v1/cvs/upload` nhận file CV (PDF / DOCX), validate kích thước và định dạng, **upload lên S3** (prefix manual upload), tạo bản ghi `candidates` / `cvs` / `cv_files`, rồi trả **`201` ngay** với `processing_status = pending`. **Trích xuất AI (Gemini)**, **upsert** chi tiết và **embedding** (BGE-M3) chạy **nền** (`BackgroundTasks`) sau khi phản hồi. Frontend nên poll chi tiết/danh sách CV theo `processing_status` (`processing` → `completed` / `failed`). Lỗi embedding được **ghi log** nhưng vẫn đánh dấu `completed` nếu phần extract/upsert thành công.

Phiên tuyển dụng phải **OPEN** và chấp nhận upload thủ công (`ensure_session_accepts_manual_upload`); sai phiên trả lỗi tương ứng.

---

## Endpoint

```
POST /api/v1/cvs/upload
```

| Thuộc tính | Giá trị |
|---|---|
| Method | `POST` |
| Content-Type | `multipart/form-data` |
| Auth | Bearer (HR / HR Manager / Hiring Manager — `require_session_viewer`) |
| Status thành công | `201 Created` |

---

## Request

### Body — multipart/form-data

| Field | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `file` | `File` | ✅ | File CV |
| `recruitment_session_id` | `UUID` (form) | ✅ | Ghi vào `cvs.recruitment_session_id` |

### Ràng buộc file

| Ràng buộc | Giá trị |
|---|---|
| Định dạng cho phép | `.pdf`, `.doc`, `.docx` |
| MIME hợp lệ | `application/pdf`, `application/msword`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| Kích thước tối đa | Theo `UPLOAD__MAX_FILE_SIZE_MB` (mặc định 10 MB) |

---

## Response — 201

Trường cụ thể lấy từ `UploadCvFileResponseDTO`; `cv_file.file_path` dạng **`s3://<bucket>/<key>`**, không còn thư mục `uploads/` local.

Ví dụ (minh họa):

```json
{
  "success": true,
  "data": {
    "candidate_id": "…",
    "cv_id": "…",
    "cv_file": {
      "id": "…",
      "cv_id": "…",
      "file_name": "nguyen_van_a.pdf",
      "file_path": "s3://your-bucket/manual-cv/….pdf",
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

---

## Mã lỗi HTTP (từ `upload.py`)

| HTTP | Tình huống (rút gọn) |
|---|---|
| 401 | Thiếu/sai Bearer token |
| 403 | Role không thuộc session viewer |
| 413 | File quá lớn (`ExtractionInputError` / validate size) |
| 415 | Sai extension / unsupported type |
| 422 | Validate file (PDF/DOCX magic), tên file quá dài, v.v. |
| 500 | `CvPersistenceError` — không liên kết được manual import / lỗi DB trước khi trả 201 |

Lỗi extract (502/503/504/422 sau upload) **không** còn trả trên HTTP; CV chuyển `processing_status = failed` trong nền — client poll để biết.

---

## Luồng xử lý

```
Client (multipart)
      ▼
upload.py → UploadAndExtractCvHandler.handle(background_tasks=…)
      │
      ├─ [đồng bộ] ensure_session_accepts_manual_upload
      ├─ [đồng bộ] UploadCvFileHandler: validate → S3 put → INSERT candidate, cv, cv_file
      ├─ [đồng bộ] record_manual_cv_import
      └─ 201 { processing_status: pending }
            ▼ (BackgroundTasks)
      ├─ processing_status → processing
      ├─ Parse PDF/DOCX → text; Gemini extract → CvDetailDTO
      ├─ UpsertCvDetailHandler
      ├─ embedding_cv (lỗi: log, vẫn completed nếu upsert OK)
      └─ processing_status = completed | failed
```

---

## Trạng thái sau khi thành công

| Bảng | Ghi chú |
|---|---|
| `candidates`, `cvs`, `cv_files` | Đã cập nhật từ extract/upsert; file trên S3 |
| `cv_embeddings` | Có thể có vector sau embed; thiếu nếu embed lỗi hoặc chưa có nội dung tương ứng |
| `gmail_cv_imports` | Bản ghi liên kết upload tay (manual) với phiên |

---

## File liên quan

| Loại | Đường dẫn |
|---|---|
| Endpoint | `src/modules/cv/presentation/api/upload.py` |
| Orchestrator | `src/modules/cv/application/use_cases/upload_and_extract_cv.py` |
| Upload S3 + INSERT | `src/modules/cv/application/use_cases/upload_cv_file.py` |
| DTO response | `src/modules/cv/presentation/dtos/upload.py` |
| Constants | `src/modules/cv/domain/constants.py` |

---

## HTTP file test (nhớ gắn Authorization trong Swagger/curl)

```http
POST http://localhost:8000/api/v1/cvs/upload
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=----FormBoundary

------FormBoundary
Content-Disposition: form-data; name="recruitment_session_id"

660e8400-e29b-41d4-a716-446655440000
------FormBoundary
Content-Disposition: form-data; name="file"; filename="nguyen_van_a.pdf"
Content-Type: application/pdf

< ./path/to/nguyen_van_a.pdf
------FormBoundary--
```
