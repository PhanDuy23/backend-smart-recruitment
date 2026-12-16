# Upload CV

Cập nhật: 14/11/2026.


## Cách upload hiện tại

Kiểm tra tích hợp master ngày 14/11/2026: đã ghép cập nhật remote đến `46d2502` (API CV và availability), giữ các chức năng mới trên master. **203 test qua**, OpenAPI tạo thành công, lint phần tối ưu qua. Phần tối ưu không thêm migration hoặc đổi request/response; không chạy migration trên DB thật trong lượt tích hợp. Upload vẫn một file/request, không khôi phục API batch.

Mỗi request upload nhận **một file CV** bằng field `file`, kèm `recruitment_session_id`. FE có thể cho chọn nhiều file nhưng gửi từng request riêng, có giới hạn đồng thời ở FE. Đã gỡ API upload-batch và demo batch local theo quyết định của người dùng; không giữ giới hạn 10/50 file cho một request.

`POST /api/v1/cvs/upload` giữ nguyên 201 + BackgroundTasks; `/upload-async` là alias tương thích 202. Chưa chuyển upload đơn sang hàng đợi DB trong thay đổi này. Hàng đợi extract/confirm cho OCR và Gmail vẫn giữ nguyên quyền ACCEPTED/phiên OPEN/HR phụ trách. Không thay dữ liệu CV đã lưu, schema DB hay code embedding.

Giữ tối ưu writer DB riêng cho kết quả extract; request/response upload đơn không đổi.

## Tổng quan

`POST /api/v1/cvs/upload` nhận file CV (PDF / DOCX / PNG / JPG / JPEG / WEBP), validate kích thước và định dạng, **upload lên S3** (prefix manual upload), tạo bản ghi `candidates` / `cvs` / `cv_files`, rồi trả **`201` ngay** với `processing_status = pending`. **Trích xuất AI (Gemini)**, enrichment, depth evaluation, **embedding** (BGE-M3) và **chấm điểm rule-based** (`CvScoringOrchestrator`) chạy **nền** (worker hoặc `BackgroundTasks`) sau khi phản hồi. Frontend poll theo `processing_status` (`processing` → `completed` / `failed`). `completed` chỉ khi **chấm điểm** xong (hoặc không có orchestrator); embedding nền xong **không** đổi status. `final_score` có thể `null` nếu thiếu JD hoặc scoring lỗi — khi đó CV có thể kẹt `processing` nếu scoring throw. Lỗi **embedding** chỉ ghi log/`error_reason`, không fail extract.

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
      ├─ [đồng bộ] record_manual_cv_import (intake_status = ACCEPTED)
      └─ 201 { processing_status: pending }
            ▼
      Worker bật (EXTRACTION__WORKER_ENABLED, mặc định):
      ├─ ghi extraction_report.job.requested_by = uploader
      ├─ CvExtractionWorker claim (claim_id, PROCESSING) → parse → Gemini →
      │   enrichment → depth eval → embedding (nền) + scoring → completed
      └─ worker tick dọn: run worker bị gián đoạn, background mồ côi >30',
          upload manual PENDING bỏ hoang >30' → FAILED (retry được)
      Worker tắt: fallback BackgroundTasks chạy process() trong process
      (job.requested_by vẫn được ghi để worker dọn khi bật lại)
```

Lưu ý race candidate: migration `j01_candidates_unique_contact` gộp trùng
theo lower(email)/phone, thêm unique index; `ExtractedCvDetailWriter` retry
một lần khi IntegrityError để merge vào bản ghi thắng cuộc.

---

## Trạng thái sau khi thành công

| Bảng | Ghi chú |
|---|---|
| `candidates`, `cvs`, `cv_files` | Đã cập nhật từ extract/upsert; file trên S3 |
| `cvs.final_score`, `cvs.score` | Sau scoring thành công; `NULL` nếu chưa chấm hoặc lỗi (CV vẫn `completed`) |
| `cv_embeddings` | Có thể có vector sau embed; thiếu nếu embed lỗi hoặc chưa có nội dung tương ứng |
| `gmail_cv_imports` | Bản ghi liên kết upload tay (manual) với phiên |

---

## File liên quan

| Loại | Đường dẫn |
|---|---|
| Endpoint | `src/modules/cv/presentation/api/upload.py` |
| Extract + score | `src/modules/cv/application/use_cases/upload_and_extract_cv.py` |
| Scoring | `src/modules/scoring/application/cv_scoring_orchestrator.py` — xem [rule scoring.md](../socring/rule scoring.md) |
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

### Tối ưu riêng persistence kết quả extract — 13/11/2026

Pipeline `UploadAndExtractCvHandler` được inject port `ExtractionDetailWriter`, triển khai SQL riêng tại `infrastructure/persistence/extracted_cv_writer.py`. Upload đơn và worker Gmail dùng cùng bước lưu này; sửa hồ sơ thủ công vẫn dùng `UpsertCvDetailHandler`/repository cũ. Không sửa bảng, cột, migration hoặc FE.

- Một session/transaction cho snapshot ứng viên, CV và các section. Không `save/commit/refresh` từng bản ghi; flush theo nhóm rồi commit một lần. Lỗi giữa chừng hoặc lỗi ràng buộc rollback cả snapshot, gồm danh mục vừa tạo.
- Tái sử dụng mapping và quy tắc merge/note của handler cũ qua adapter riêng; tránh tải quan hệ không dùng, cache bản ghi đã đọc. Đọc skill/language theo danh sách tên; insert danh mục thiếu theo lô với `ON CONFLICT DO NOTHING` rồi resolve ID. Tên trùng chính xác trong một snapshot giữ mục đầu tiên, tránh trùng liên kết.
- Gộp xóa mục cũ theo danh sách ID/CV, gom insert/update trong flush. Khóa ứng viên/CV khi đọc để ghi; chuẩn hóa datetime theo timezone của cột, không dựa vào refresh để chuyển epoch domain.
- Log `cv.extraction_persistence`, `duration_ms` cho bước lưu đã commit, chỉ ghi ID/thời gian. File gốc, text/report, trạng thái queue và embedding vẫn có lifecycle riêng; không tuyên bố cả S3 → AI → DB là một transaction.

Kiểm tra cùng snapshot đã lưu của `10247517.pdf` (88 skill, 5 kinh nghiệm, 3 học vấn, 3 chứng chỉ); đổi ID mục con thành ID mới để mô phỏng snapshot extract, chạy DB thật trong transaction ngoài + SAVEPOINT rồi rollback:

| Cách lưu | Thời gian lưu chi tiết | SQL | Commit session |
|---|---:|---:|---:|
| Repository cũ | 173,695 giây ≈ 2,895 phút | 1.263 | 200 |
| Writer mới, đo tách biệt | 2,484 giây ≈ 0,041 phút | 20 | 1 |
| Writer mới, kiểm tra lại nội dung | 8,440 giây ≈ 0,141 phút | 32, gồm đọc kiểm tra sau lưu | 1 |

Kiểm tra lại xác nhận số mục và title/summary/note/kinh nghiệm tổng/phiên đúng snapshot. Sau mọi lượt rollback, snapshot gốc không đổi. Không gọi Gemini/S3/embedding trong phép so sánh này. Tài nguyên/tải hệ thống khác nhau giữa lượt đo, chỉ một hồ sơ; không coi đây là cam kết latency production. Lịch sử giữ một lượt mới lỗi timestamp trước khi sửa, không dùng lượt lỗi tính tốc độ. Báo cáo workspace: `CV_OCR/result/db-writer-real-comparison.json`.

SQLite in-memory với cùng snapshot tổng hợp 20 skill: **135 → 24 SQL**, **48 → 1 commit**. Hồi quy **199 test đạt** (195 có sẵn + 4 ca tạm), gồm các section, thay mục con, giữ note, tên trùng, rollback lỗi giữa chừng và lỗi FK khi flush. Test/script tạm đã xóa; số liệu giữ trong `CV_OCR/result/db-writer-optimization.json`.

**Tiếp theo:** restart BE, thử upload từng CV để đo toàn luồng (S3, Gemini, DB trạng thái, embedding). Chưa tăng concurrency và không suy thời gian lưu chi tiết thành tổng thời gian CV.

### Đo upload mới → Gemini → DB, không embedding — 14/11/2026

Đã chạy thật một PDF `10247517.pdf` qua upload application handler với S3 mới, parser, Gemini `gemini-3.5-flash-lite` và writer DB mới. Không gọi HTTP/FE; bytes đầu vào có sẵn, xử lý đồng bộ để đo, không tính middleware/auth HTTP, truyền file từ trình duyệt, chờ queue hoặc tải lại S3 của worker. Phiên được validate và dùng HR phụ trách thực tế.

| Bước | Giây | Phút |
|---|---:|---:|
| Upload S3 + tạo candidate/CV/file ban đầu | 3,131 | 0,052 |
| Trong bước trên: S3 PutObject, không cộng thêm vào tổng | 0,626 | 0,010 |
| Parse PDF có text | 0,158 | 0,003 |
| Gemini + validate | 9,730 | 0,162 |
| Lưu chi tiết DB | 1,572 | 0,026 |
| Kiểm tra phiên, tiếp nhận, lưu text/trạng thái và phần còn lại | 6,510 | 0,109 |
| **Tổng upload handler → hoàn tất, không embedding** | **21,101** | **0,352** |

Đọc được 7.334 ký tự, không OCR; kết quả completed và kiểm tra hồ sơ/file/text/bản ghi tiếp nhận đã có trong DB trước rollback. Lượt này tạm thay callable embedding bằng no-op **chỉ trong script đo**, không sửa source embedding/DI production. Timeout thử Gemini 60 giây/request, 120 giây/tổng; không thay `.env`.

Mọi session DB bind transaction ngoài với SAVEPOINT rồi rollback; xác nhận file thử không còn trong DB, bản ghi file gốc không đổi. Xóa đúng object S3 mới được tạo và HEAD xác nhận không còn; không giữ hồ sơ/file thử. Tổng thời gian không gồm bước đối chiếu/rollback/dọn S3. Script tạm đã xóa; giữ số liệu tại `CV_OCR/result/fresh-upload-no-embedding.json` (workspace).

Đây là một native PDF và phép thử handler trong transaction rollback, không phải tốc độ trung bình hoặc phép đo end-to-end FE/worker. Bước tiếp theo: thử upload từng CV trên FE, tách riêng thời gian chờ nếu cần; chưa tăng concurrency từ một mẫu này.
