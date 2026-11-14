# Phase 2 — Extract CV bằng Gemini

Đã triển khai luồng text → Gemini → JSON → DB. Không tạo file `.md` trung gian.

**Cập nhật OCR:** parser đã nối SenOCR-Vi cho PNG/JPG/JPEG/WEBP và trang PDF scan; DOCX/trang PDF có text vẫn đọc bằng thư viện. File PDF trộn loại trang giữ đúng thứ tự. OCR chưa hoàn tất lưu text/report vào các trường hiện có và chờ HR duyệt; chưa gọi Gemini. Không thêm bảng/cột. Cấu hình, giới hạn và hướng dẫn: [docs OCR](../../ocr/README.md).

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
Upload PDF/DOCX/ảnh → Parse text hoặc OCR theo trang → Lưu extracted_text/report
    → Nếu OCR chưa hoàn tất: review_required → HR xác nhận text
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
uv sync --extra ocr --locked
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

Mở `http://localhost:8000/docs` nếu `SERVER__PORT=8000`. Chọn `POST /api/v1/cvs/upload`, chọn file PDF/DOCX. Cần cấu hình `DATABASE__URL` truy cập được. Thay `.env` phải restart BE; script CLI nạp lại cấu hình mỗi lần chạy.

Upload gửi `file` và `recruitment_session_id` bắt buộc, lưu S3 và chạy BackgroundTasks như master; `/upload-async` (202) dùng cùng lifecycle để tương thích. Theo dõi `GET /api/v1/cvs/files/{id}/extraction` bằng tài khoản được phép. Endpoint extract/confirm dùng queue bền vững; CV tiếp nhận phải ACCEPTED trong phiên OPEN và do HR được phân công thao tác. Nếu cần duyệt, gửi text đã kiểm tra đến `POST /api/v1/cvs/files/{id}/extraction/confirm`. CLI cũng nhận đường dẫn ảnh, dùng `uv run --extra ocr python scripts/extract_cv.py "../CV_OCR/test001.png" --raw-text --debug`; exit 2 nghĩa chưa gọi Gemini vì text cần duyệt.

Kết quả upload mong đợi: HTTP **201**, có `candidate_id`, `cv_id`, `recruitment_session_id` và CV file ban đầu `pending`; background cập nhật processing/completed/review_required/failed. Kiểm tra sau khi chạy: `extracted_text` được lưu, các bảng chi tiết có thông tin khi extract hợp lệ. Response upload không chứa toàn bộ profile. `completed` xác nhận xử lý/lưu xong, không chứng minh độ chính xác nội dung.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| Thiếu key / API từ chối cấu hình | Kiểm tra key, quyền model và model ID trong project; không chia sẻ key |
| Timeout | Kiểm tra mạng/dịch vụ; `TIMEOUT_SECONDS=0` và `TOTAL_TIMEOUT_SECONDS=0` bỏ timeout phía ứng dụng, không bỏ giới hạn phía nhà cung cấp |
| Chờ lâu khi timeout bằng 0 | Có thể dừng CLI bằng Ctrl+C; chưa thể kết luận do model xử lý chậm hay mạng |
| HTTP 429 / quota | Kiểm tra quota/tier trong AI Studio, đợi quota phục hồi hoặc giảm số request |
| HTTP 5xx | Dịch vụ lỗi tạm thời; retry có giới hạn, thử lại sau |
| Output bị cắt / JSON sai | Không lưu output; kiểm tra giới hạn output và schema/model |
| Parse failed / không có text | Kiểm tra file hỏng, mật khẩu, model OCR local và giới hạn ảnh/trang |
| review_required | Đọc report OCR, sửa/xác nhận text; Gemini chưa được gọi cho text chưa hoàn tất |
| Lỗi DB | Kiểm tra kết nối/quyền/constraints; upload có thể đã tạo file và hồ sơ failed |

CLI chỉ giữ text trong bộ nhớ và in nếu yêu cầu; việc lưu text khi Gemini lỗi thuộc pipeline upload BE.

## Ghi nhận sau khi tự test

Đã kiểm tra OCR thật và Gemini thật trên test001; không coi test mock hoặc một JSON hợp lệ là đánh giá chất lượng toàn bộ. Sau mỗi lần thử ghi ngắn vào bảng, không đưa key vào tài liệu:

| CV mẫu | Model | Thời gian | Field đúng/thiếu/sai | Kết quả/lỗi |
|---|---|---|---|---|
| test001.png → OCR → Gemini | gemini-2.5-flash | Gọi Gemini sau sửa URL: 5,60 giây, dùng lại text OCR thật | JSON hợp lệ; nhận tên, 8 skills, 2 work entries; chưa chấm độ đúng từng field | Lần đầu lỗi URL thiếu scheme; đã chuẩn hóa bare-domain HTTPS, giữ lịch sử lỗi/503 trong report |

Text OCR thật có 16 crop EOS, trùng text benchmark. PDF ba trang native/scan/native được kiểm tra bằng model thật; lượt kiểm tra không ghi DB/S3/embedding hoặc gửi email. 70 kiểm tra tự động (32 ca tạm + 38 ca có sẵn) qua; file test tạm được xóa sau tổng hợp. Chi tiết kết quả ở [báo cáo chung](../../../../CV_OCR/result/README.md) và JSON `extract-integration.json` cùng thư mục báo cáo.

## Tối ưu ở bản đầu

- CV ngắn trong giới hạn model: gửi toàn bộ text một lần để giữ ngữ cảnh, chưa cần gọi riêng từng section.
- Giữ xuống dòng/thứ tự nội dung; không cắt text âm thầm hoặc làm sạch quá mức.
- Chọn model bằng thử nghiệm chất lượng, thời gian và chi phí; chưa kết luận model nào tối ưu trước khi đo.
- Tận dụng parser, CVProfile, mapper và bảng hiện có; chưa cần RAG, embedding hoặc queue.
- Không log raw CV/API key; không tự ghi đè hồ sơ đã được người dùng chỉnh sửa.

## Giới hạn

### Baseline tốc độ — 13/11/2026

Đo thêm ba ảnh tuần tự trong cùng tiến trình: test001 cold tổng **3,268 phút**; test002 warm **3,818 phút**; test004 warm **3,367 phút**. Trung bình hai mẫu warm: OCR **3,434 phút**, Gemini **0,159 phút**, tổng **3,593 phút/CV**. Cả ba hoàn tất, không ghi DB/S3/embedding. Mỗi mẫu một lượt, không phải p95 hay tốc độ đại diện toàn hệ thống; khác ảnh nên chưa suy ra lợi ích cold/warm chính xác. RAM quan sát khoảng 4,3 GB. Giữ cấu hình production; bước tiếp theo là phân tích thời gian từng vùng/token OCR trước khi điều chỉnh chất lượng hoặc concurrency. [Kết quả chi tiết](../../../../CV_OCR/result/parse-extract-warm-timing.json).

Đã chạy thật parser BE → Gemini `gemini-3.5-flash-lite`, không ghi DB/S3/embedding. Native PDF: parse **0,086 s**, Gemini **11,046 s**, tổng **11,133 s**. Ảnh test001: OCR **191,828 s** gồm nạp model lần đầu, Gemini **5,850 s**, tổng **197,678 s**. Mỗi mẫu một lượt; chưa phải tốc độ trung bình hoặc thời gian end-to-end upload.

Xem [bảng kết quả chung](../../../../CV_OCR/result/README.md). Bước tiếp theo: đo OCR khi model đã nạp và thêm mẫu trước khi tối ưu; giữ nguyên cấu hình production ở lượt này.

Parse text không đảm bảo lấy được 100% nội dung. CV scan, chữ trong ảnh hoặc bố cục nhiều cột có thể thiếu/sai thứ tự; Gemini nhận text không đọc lại được phần đã mất. Nếu gặp nhiều trường hợp này, thử OCR hoặc gửi PDF trực tiếp bằng [document understanding](https://ai.google.dev/gemini-api/docs/document-processing).

JSON đúng schema chưa chắc dữ kiện đúng với CV, nên vẫn cần kiểm tra kết quả thực tế.
