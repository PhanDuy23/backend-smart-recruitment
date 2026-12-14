# Rule Sequence Diagram (PlantUML)

Áp dụng khi vẽ sơ đồ tuần tự mô tả luồng xử lý nghiệp vụ.

---

## 1. Participant & Actor
- Dùng `actor` cho người dùng thực (HR, HiringManager, Candidate...).
- Dùng `participant` cho các thành phần phần mềm (Service, Handler...).
- Dùng `database` cho **từng bảng DB riêng biệt** — mỗi bảng là một cột participant độc lập (candidates, cvs, cv_files...), không gộp chung thành một cột "PostgreSQL".
- Dùng `collections` cho storage/queue (S3, Redis...).
- Đặt alias ngắn gọn: `database "cv_files" as TblCvFile`.
- Sắp xếp participant từ trái sang phải theo chiều luồng dữ liệu: actor → handler → entity DB.

## 2. Phân đoạn & nhóm
- **Không dùng** `box` chia tầng (API Layer, Application Layer...) — làm diagram rối.
- **Không dùng** `== Giai đoạn N: ... ==` chia nhỏ — làm diagram phân mảnh.
- Dùng `alt / else` cho nhánh điều kiện, `loop` cho vòng lặp, `opt` cho bước tùy chọn.
- Dùng `par` cho các bước chạy song song.

## 3. Message & mũi tên
- `->` : message đồng bộ (gọi và chờ).
- `-->` : message trả về (response).
- `->>` : message bất đồng bộ (gửi và không chờ, ví dụ: enqueue, notification).
- `->x` : message thất bại / lỗi.
- **Mỗi mũi tên ghi số thứ tự tăng dần** từ 1 ở đầu diagram: `1. Chọn file, click Upload`, `2. uploadCv(file, session_id)`.
- Nhãn mũi tên giữa participant: **tiếng Việt ngắn, dễ hiểu** (vd. «Đọc file», «Chấm điểm theo JD»); không bắt buộc ghi tên hàm đầy đủ.
- Self-message trên cột **database**: ghi thao tác DB ngắn — `insert(Entity)`, `update()`, `delete()`, `getOrCreate()`; không ghi SQL.

## 4. Self-message trên cột entity DB
- Khi gọi đến một bảng DB, dùng **self-message** (`TblCv -> TblCv`) để thể hiện thao tác trực tiếp lên bảng đó.
- Chỉ ghi tên hàm cuối cùng gọi DB: `insert()`, `getById()`, `upsertByEmail()`, `update()`.
- Không ghi SQL (`INSERT INTO ...`, `SELECT * FROM ...`).

## 5. Activate / Deactivate
- Dùng `activate` / `deactivate` để thể hiện thời gian sống của một xử lý.
- Với các bước quan trọng (Gemini call, S3 upload, DB write) phải có activate/deactivate rõ ràng.

## 6. Note & comment
- Dùng `note over` hoặc `note right of` để giải thích bước quan trọng hoặc điều kiện đặc biệt.
- Hạn chế note — chỉ dùng khi thực sự cần giải thích thêm.

## 7. Layout & cú pháp
- `skinparam sequenceMessageAlign center` để căn nhãn.
- `skinparam maxMessageSize 220` tránh truncate.
- `skinparam shadowing false`, `skinparam DefaultFontName Arial`.
- Mỗi diagram xuất file `.puml` riêng biệt.
- Tên file: `seq-<tên-chức-năng>.puml`.

## 8. Tách file
- Mỗi luồng chức năng độc lập là một file riêng.
- Nếu hai luồng có phần chung (ví dụ pipeline extraction), tham chiếu bằng note thay vì lặp lại.
- Luồng upload và worker extraction tách file vì thời điểm khác nhau (async).
- Pipeline sau worker (giả định `EXTRACTION__WORKER_ENABLED=true`):
  - `seq-cv-upload.puml` — FE → API đến **201**; ghi S3 + INSERT + `job.requested_by` (await, trước response); không vẽ intake Gmail/manual import
  - `seq-cv-extraction.puml` — poll, parse, Gemini extract, enrich, lưu chi tiết DB
  - `seq-cv-depth-score-embed.puml` — depth LLM, chấm điểm JD, embedding, `COMPLETED`
- Không vẽ nhánh FastAPI `BackgroundTasks` khi mô tả luồng worker chuẩn.

## 9. Độ chính xác
- Tên hàm phải lấy từ code thực, không đặt tên tùy tiện.
- Thứ tự các bước phải đúng với luồng thực thi trong code.
- Ghi rõ điều kiện rẽ nhánh bằng `alt/opt`.
