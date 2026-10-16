# Phase 2 — Extract CV bằng Gemini

Đã triển khai luồng text → Gemini → JSON → DB. Không tạo file `.md` trung gian.

## Chạy phase 2

Thêm vào `.env` ở root backend rồi khởi động lại server:

```dotenv
EXTRACTION__API_KEY=your_google_ai_studio_api_key
EXTRACTION__MODEL=gemini-2.5-flash
EXTRACTION__TIMEOUT_SECONDS=0
EXTRACTION__TOTAL_TIMEOUT_SECONDS=0
```

Model cấu hình được; chọn model có quyền truy cập và còn được hỗ trợ trong project. Không commit key. Upload qua endpoint hiện có. Thiếu key trả 503. Bộ extract rule/regex phase 1 đã được xóa; pipeline chỉ parse text và extract bằng Gemini.

Timeout, số lần thử, concurrency, text/output limit nằm trong `.env.example`. Retry chỉ áp dụng lỗi mạng/quota/5xx tạm thời. Output bị cắt hoặc sai schema không được lưu; raw text vẫn được giữ. Ngày chỉ có tháng/năm được để null và giữ thời gian gốc trong description.

Đã kiểm thử adapter bằng mock và pipeline với SQLite test; cần key thật để xác nhận model/schema trên Gemini và đo chất lượng. Persistence hiện có commit từng thao tác, chưa bảo đảm rollback toàn bộ detail khi một section lỗi; transaction/UoW là phần cần bổ sung nếu muốn lưu snapshot nguyên khối.

## Workflow

Kinh nghiệm được lưu và trả API bằng **số tháng nguyên**:
`skills[].months_of_experience` và `total_months_of_experience`.
Ví dụ: 1 năm → 12; 1 năm 6 tháng → 18; 10 tháng → 10; không rõ → null.
FE tự quy đổi tháng sang năm khi hiển thị. Không cộng thời gian các kỹ năng
để suy ra tổng kinh nghiệm. GPA vẫn là số thập phân (3.38), thang điểm
4.0 được giữ trong mô tả học vấn.

Migration `c42e9b17a803` đổi tên cột cũ và chuyển năm sang tháng bằng
`ROUND(years * 12)`. API filter dùng `min_total_months`, `max_total_months`
và `skills.items[].min_months`; sort dùng `total_months_of_experience`.

```text
Upload PDF/DOCX → Parse text → Lưu extracted_text
    → Gửi text + prompt + schema cho Gemini
    → Nhận JSON → Validate → Map vào CVProfile → Lưu DB
```

Hướng này phù hợp để nâng cấp phase 1 khi parser đọc đủ text và đúng thứ tự. Tận dụng parser và luồng lưu dữ liệu hiện có; mức tối ưu cần được đo bằng CV mẫu.

## Nội dung đã triển khai

1. Định nghĩa schema: ứng viên, thông tin CV, kỹ năng, ngoại ngữ, học vấn, kinh nghiệm, dự án, chứng chỉ. Backend quản lý ID và trạng thái.
2. Viết prompt: chỉ lấy dữ kiện có trong CV, giữ đúng từng mục, không tự thêm thông tin; thiếu thì null hoặc danh sách rỗng.
3. Tích hợp API Gemini; key/model lấy từ cấu hình, có timeout và retry giới hạn cho lỗi tạm thời.
4. Yêu cầu structured output theo JSON Schema, kiểm tra kiểu dữ liệu/ngày/enum rồi map vào CVProfile. [Tài liệu Gemini](https://ai.google.dev/gemini-api/docs/structured-output).
5. Lưu text trước khi gọi Gemini; lỗi API vẫn giữ text. Chỉ completed khi lưu chi tiết thành công; lỗi thì failed.
Phần cần thực hiện tiếp: thử Gemini thật trên CV mẫu, đối chiếu CV gốc về độ đúng field, đủ mục, thời gian và chi phí. Kết quả phase 1 nếu dùng so sánh lấy từ baseline đã lưu; code rule-based không còn trong pipeline.

## Cách chạy và kiểm tra

Chạy trong thư mục `backend-smart-recruitment`, chuẩn bị môi trường một lần:

```powershell
uv sync
```

**Chỉ kiểm tra text parser**, không gọi Gemini và không ghi DB:

```powershell
uv run python scripts/extract_cv.py "tests/fixtures/cv/Sample CV.docx" --parse-only
```

Với file `Cv-03.pdf`:

```powershell
uv run python scripts/extract_cv.py "tests/fixtures/cv/Cv-03.pdf" --parse-only
```

**Extract bằng Gemini qua terminal**, chưa cần chạy BE và không ghi DB:

```powershell
uv run python scripts/extract_cv.py "tests/fixtures/cv/Sample CV.docx" --raw-text
```

Với file `Cv-03.pdf` (in text đã parse, sau đó gọi Gemini và in profile hoặc lỗi):

```powershell
uv run python scripts/extract_cv.py "tests/fixtures/cv/Cv-03.pdf" --raw-text
```

Thay đường dẫn bằng CV của bạn hoặc `tests/fixtures/cv/Sample CV_pdf.pdf` để thử PDF. Script in `RAW TEXT` trước, rồi chờ Gemini; thành công in `PROFILE` dạng JSON với các section và field. ID/file metadata có thể null vì đây là preview, không phải upload vào DB. CLI in CV ra terminal theo yêu cầu; không chia sẻ output chứa thông tin cá nhân.

**Chạy BE để kiểm tra luồng lưu DB:**

```powershell
uv run python src/main.py
```

Mở `http://localhost:8000/docs` nếu `SERVER__PORT=8000`. Chọn `POST /api/v1/cvs/upload`, nhập `tenant_id` dạng UUID và chọn file PDF/DOCX. Cần cấu hình `DATABASE__URL` truy cập được. Thay `.env` phải restart BE; script CLI nạp lại cấu hình mỗi lần chạy.

Kết quả upload mong đợi: HTTP **201**, có `candidate_id`, `cv_id` và CV file ở trạng thái `completed`. Kiểm tra DB: `extracted_text` được lưu, các bảng chi tiết có thông tin tương ứng. Response upload không chứa toàn bộ profile. `completed` xác nhận xử lý/lưu xong, không chứng minh độ chính xác nội dung.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| Thiếu key / API từ chối cấu hình | Kiểm tra key, quyền model và model ID trong project; không chia sẻ key |
| Timeout | Kiểm tra mạng/dịch vụ; `TIMEOUT_SECONDS=0` và `TOTAL_TIMEOUT_SECONDS=0` bỏ timeout phía ứng dụng, không bỏ giới hạn phía nhà cung cấp |
| Chờ lâu khi timeout bằng 0 | Có thể dừng CLI bằng Ctrl+C; chưa thể kết luận do model xử lý chậm hay mạng |
| HTTP 429 / quota | Kiểm tra quota/tier trong AI Studio, đợi quota phục hồi hoặc giảm số request |
| HTTP 5xx | Dịch vụ lỗi tạm thời; retry có giới hạn, thử lại sau |
| Output bị cắt / JSON sai | Không lưu output; kiểm tra giới hạn output và schema/model |
| Parse failed / không có text | Kiểm tra file hỏng, PDF có mật khẩu hoặc CV scan cần OCR |
| Lỗi DB | Kiểm tra kết nối/quyền/constraints; upload có thể đã tạo file và hồ sơ failed |

CLI chỉ giữ text trong bộ nhớ và in nếu yêu cầu; việc lưu text khi Gemini lỗi thuộc pipeline upload BE.

## Ghi nhận sau khi tự test

Chưa xác nhận extract Gemini thật thành công trên bộ CV mẫu; không coi test mock là đánh giá chất lượng. Sau mỗi lần thử, ghi ngắn vào bảng này, không đưa dữ liệu cá nhân/key vào tài liệu:

| CV mẫu | Model | Thời gian | Field đúng/thiếu/sai | Kết quả/lỗi |
|---|---|---|---|---|
| Chưa ghi nhận | — | — | — | — |

## Tối ưu ở bản đầu

- CV ngắn trong giới hạn model: gửi toàn bộ text một lần để giữ ngữ cảnh, chưa cần gọi riêng từng section.
- Giữ xuống dòng/thứ tự nội dung; không cắt text âm thầm hoặc làm sạch quá mức.
- Chọn model bằng thử nghiệm chất lượng, thời gian và chi phí; chưa kết luận model nào tối ưu trước khi đo.
- Tận dụng parser, CVProfile, mapper và bảng hiện có; chưa cần RAG, embedding hoặc queue.
- Không log raw CV/API key; không tự ghi đè hồ sơ đã được người dùng chỉnh sửa.

## Giới hạn

Parse text không đảm bảo lấy được 100% nội dung. CV scan, chữ trong ảnh hoặc bố cục nhiều cột có thể thiếu/sai thứ tự; Gemini nhận text không đọc lại được phần đã mất. Nếu gặp nhiều trường hợp này, thử OCR hoặc gửi PDF trực tiếp bằng [document understanding](https://ai.google.dev/gemini-api/docs/document-processing).

JSON đúng schema chưa chắc dữ kiện đúng với CV, nên vẫn cần kiểm tra kết quả thực tế.
