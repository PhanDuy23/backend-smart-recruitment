# OCR — SenOCR-Vi

## Model hiện tại

- Model sử dụng: [VietAlphaLabs/SenOCR-Vi](https://huggingface.co/VietAlphaLabs/SenOCR-Vi).
- Revision: `9c52e6f53ef85434be57f51a8993d7facf12c2f6`.
- Giấy phép: Apache-2.0.
- Thư mục local: `backend-smart-recruitment/.cache/ocr/candidates/SenOCR-Vi/`.
- Trọng số khoảng 3,84 GB; checksum và thông tin bản tải nằm trong `download-manifest.json` cạnh model.
- Thư viện: PyTorch, Transformers và Pillow; extra cài đặt trong project là `ocr`.

## Trạng thái tích hợp

**Đã nối SenOCR-Vi vào parser của luồng extract BE.** DOCX lấy text như trước; PDF xét từng trang để dùng text layer hoặc OCR; ảnh PNG/JPG/JPEG/WEBP dùng OCR. Text hoàn tất được chuyển vào Gemini hiện có. OCR chưa hoàn tất giữ text và chuyển `review_required`, chưa gọi Gemini.

Model đã được thử trên **17 CV: 14 tiếng Việt, 3 tiếng Anh**; các lượt hồi quy có replay crop giống từng pixel. Hoàn tất crop không đồng nghĩa đầy đủ thông tin; vẫn sai dấu tên ở test002/test016. Nhãn provisional và mẫu đã dùng để phát triển nên chưa chứng minh đạt 95% trên tập độc lập. Lịch sử được giữ trong báo cáo chung.

## Luồng extract và nơi lưu dữ liệu

```text
DOCX / trang PDF có text → parser thư viện ┐
Ảnh / trang PDF scan → prepare_regions → SenOCR-Vi ┘
    → lưu extracted_text + extraction_report
    → OCR hoàn tất: Gemini → validate JSON → luồng lưu chi tiết hiện có
    → OCR chưa hoàn tất: review_required → HR sửa/xác nhận text → Gemini
```

- [runtime.py](../../src/modules/ai/senocr/runtime.py): nạp model local khi OCR lần đầu, CPU FP32/greedy; lock tuần tự suy luận, dùng chung model qua DI APP trong mỗi tiến trình. Chỉ đọc checkpoint/manifest đúng revision, không tự tải model hoặc thực thi remote code.
- [service.py](../../src/modules/ai/senocr/service.py): dùng pipeline vùng đã kiểm tra; trả `ParsedCV(text, ocr_report)` với trang/crop/trạng thái/lý do dừng/audit. `confidence_available=false`: không gán điểm confidence giả.
- [file_parser.py](../../src/modules/ai/extract/infrastructure/parsers/file_parser.py): ảnh xử lý EXIF và nền alpha trắng. [pdf_parser.py](../../src/modules/ai/extract/infrastructure/parsers/pdf_parser.py): giữ thứ tự trang native/OCR/blank. Trang có ảnh lớn chiếm ít nhất 50% diện tích và dưới 200 ký tự chữ/số được OCR để không nhầm footer là toàn CV. Đây là heuristic, chưa phát hiện mọi lớp text bị lỗi.
- OCR sinh lặp, hết token/thời gian, output rỗng hoặc lỗi một vùng: `needs_review=true`; giữ cả text một phần/rỗng cho HR. Thiếu model/cấu hình hoặc OCR đang bận trả lỗi phù hợp để thử lại. Giới hạn thời gian là kiểm tra hợp tác trong vòng sinh token, không kill cưỡng bức native inference.
- **Không thêm bảng/cột/migration:** dùng `cv_files.extracted_text`, `cv_files.extraction_report` và trạng thái `review_required` đã có. DB cần các migration hiện có, gồm `e13db56fa789`. Giữ phân quyền xác nhận text hiện tại; Gmail sync không tự enqueue extract.
- Gemini vẫn kiểm tra schema. URL có tên miền rõ như `linkedin.com/in/demo` được chuẩn hóa `https://...`; không suy ra tên miền từ tên ứng viên. Lỗi provider/schema giữ text, không coi profile là thành công.

## Cấu hình và kiểm tra local

Chạy tại root backend; các biến `OCR__...` đầy đủ trong `.env.example`:

| Cấu hình | Mặc định |
|---|---|
| `OCR__ENABLED`, `OCR__MODEL_DIR` | `true`, `.cache/ocr/candidates/SenOCR-Vi` (tương đối root BE) |
| `OCR__CPU_THREADS` | 8 |
| `OCR__MAX_PAGES`, `OCR__MAX_IMAGE_PIXELS` | 20 trang PDF, 16.000.000 pixel ảnh |
| `OCR__MAX_SIDE`, `OCR__PDF_DPI` | 3000 px, 144 DPI; render bị giới hạn cạnh/số pixel |
| `OCR__MAX_NEW_TOKENS` | 2048 mỗi crop |
| `OCR__REGION_TIMEOUT_SECONDS`, `OCR__DOCUMENT_TIMEOUT_SECONDS` | 120 / 600 giây |
| `OCR__QUEUE_WAIT_SECONDS` | 30 giây chờ lock |

```powershell
uv sync --extra ocr --locked
uv run --extra ocr python scripts/extract_cv.py "../CV_OCR/test001.png" --parse-only --debug
uv run --extra ocr python scripts/extract_cv.py "../CV_OCR/test001.png" --raw-text --debug
```

CLI không ghi DB; exit 0 thành công, 1 lỗi, 2 cần HR duyệt text (không gọi Gemini). Máy hiện tại đã có model/cache; máy khác cần chuẩn bị checkpoint và `download-manifest.json`. Không commit model hoặc key.

Khởi động lại BE sau cập nhật. OCR CPU có thể mất vài phút; ưu tiên các endpoint có sẵn:

1. Upload gửi `file` và `recruitment_session_id` bắt buộc. `POST /api/v1/cvs/upload` giữ luồng S3 + BackgroundTasks của master (201); `/upload-async` là endpoint tương thích 202 dùng cùng handler, trả `cv_file_id`. Hai endpoint upload này không phải enqueue vào hàng đợi bền vững.
2. `GET /api/v1/cvs/files/{id}/extraction` → trạng thái, text và report.
3. `POST /api/v1/cvs/files/{id}/extract` và `/extraction/confirm` dùng hàng đợi bền vững. CV tiếp nhận phải được ACCEPTED, phiên OPEN và đúng HR phụ trách theo phân quyền hiện có. Nếu `review_required`, gửi `{"text":"text HR đã kiểm tra"}` đến endpoint confirm để tiếp tục; upload không bỏ qua bước kiểm tra quyền/tiếp nhận này.

Ảnh động/nhiều frame, PDF có mật khẩu hoặc vượt giới hạn bị từ chối. DOCX chỉ đọc text XML; chưa OCR ảnh nhúng trong DOCX. Bước phân vùng/OCR hoàn tất và JSON hợp lệ vẫn cần kiểm tra độ đúng nội dung trước quyết định tuyển dụng.

Đã kiểm tra 70 ca tự động (32 ca tạm, 38 ca hồi quy có sẵn), CLI native parse-only, OCR thật test001 (16 crop EOS, text trùng benchmark), PDF native/scan/native bằng model thật và Gemini thật sau sửa URL (JSON/CVProfile hợp lệ). Không ghi DB thật/S3/embedding hoặc gửi mail trong lượt thử. Kết quả/lịch sử lỗi và giới hạn đánh giá ở [báo cáo chung](../../../CV_OCR/result/README.md); script và dữ liệu test tạm đã xóa sau tổng hợp.

## Công việc tiếp theo

### Ghép master vào feat/OCR

Giữ source `ai/senocr` và `ai/extract` của nhánh OCR. Giữ batch embedding, cập nhật CV/JD, xác thực/session bắt buộc và lưu S3 của master. Các điểm nối được ghép thủ công: startup/DI worker OCR, report/chờ duyệt trong luồng background, truyền session đến upsert, MIME ảnh và worker đọc đúng prefix `cv/manual` hoặc `cv/email` theo nguồn đã lưu. Worker không xóa file tạm thuộc caller; lỗi tạo nguồn parse được đánh dấu failed.

`/upload-async` dùng cùng lifecycle upload/background của master; các endpoint extract/confirm vẫn giữ queue bền vững và quyền HR cũ. Sửa `CandidateEmail` kế thừa `GmailTableBase` vì alias `Base` chỉ được khai báo sau model trên master. Test SQLite được bổ sung hàm tương thích `jsonb_typeof` cho metadata chung; không sửa schema nghiệp vụ để né test.

Migration `f19a72bce064` chỉ nối hai head `c7e4a91b2d03`/`e13db56fa789`, **không thêm bảng/cột hoặc sửa dữ liệu**. Chưa chạy migrate DB trong lượt merge. App import/OpenAPI qua, Alembic có một head; 202 test qua (195 có sẵn + 7 ca ghép OCR tạm, xóa sau kiểm tra). Các kiểm tra không gọi model/Gemini/AWS thật.

Dùng model có sẵn, **không fine-tune**. Tiếp theo kiểm tra qua hàng đợi bằng tài khoản HR và CV thực tế được phép dùng; soát tên/email/điện thoại, thứ tự/độ đủ section và kết quả lưu. Cần CV tiếng Việt mới với nhãn độc lập để đánh giá chất lượng, tách khỏi kiểm tra tích hợp kỹ thuật.

## Thuật toán và quy tắc đang áp dụng

Đối chiếu với code hiện tại. **Thuật toán chuẩn** là kỹ thuật có tên; **heuristic** là quy tắc/ngưỡng hình học tự xây dựng, chưa được học từ dữ liệu. SenOCR-Vi là model nhận dạng, không phải tên chung của các bước tiền xử lý.

| Bước | Tên / phân loại | Công dụng và cách áp dụng | Code |
|---|---|---|---|
| Tạo mask trên trang sáng | **Global intensity thresholding** — ngưỡng cường độ cố định | Đổi grayscale, chọn pixel `gray < 170` khi trang ít panel tối. Đây là nhánh dự phòng hiện tại. | [foreground.py](../../src/modules/ai/senocr/foreground.py), `foreground_mask` |
| Tạo mask sáng/tối | **Grayscale mathematical morphology**: erosion, dilation, opening, closing; **white top-hat / black top-hat** | Opening = erosion rồi dilation; closing theo thứ tự ngược lại. Lấy `I − opening(I)` và `closing(I) − I` để tìm nét sáng/tối; dùng min/max sliding window hai trục. | [foreground.py](../../src/modules/ai/senocr/foreground.py), `_extreme`, `foreground_mask` |
| Ước lượng nền cục bộ | **Median / IQR statistics** + heuristic tương phản | Thống kê tile 64×64 để chọn nhánh nền tối; kết hợp top-hat với chênh lệch nền hơn 30 mức xám. Đây là quy tắc cục bộ tự xây dựng. | `foreground_mask` |
| Tách khối/cột | **Horizontal/vertical projection profiles** + **recursive whitespace partitioning (XY-cut-inspired)** | Chiếu mask theo hàng/cột, tìm khoảng trắng rồi chia đệ quy; ưu tiên khe cột. Đây là biến thể tự xây dựng theo ý tưởng XY-cut, có ngưỡng khe hẹp/nhiễu và bảo vệ header. | [layout.py](../../src/modules/ai/senocr/layout.py), `detect_regions`, `split_tall_regions` |
| Tìm icon màu | **Connected-component labeling (CCL)** trên các run pixel, kết hợp **Union–Find / Disjoint Set Union** có path compression | Nối các đoạn pixel màu giữa những hàng kề nhau; lọc component bằng tỷ lệ khung, độ đặc và phần trắng. Xóa badge phù hợp trên bản sao ảnh nhận dạng. | [fields.py](../../src/modules/ai/senocr/fields.py), `remove_color_icons` |
| Phân biệt ảnh và chữ | **Shannon entropy**, histogram mức xám, local smoothness; heuristic lọc vùng | Entropy 64 bin kết hợp vùng midtone/trơn để tìm ảnh. Entropy theo hàng/cột giúp tìm dải ảnh/caption hoặc lõi ảnh trong nền rộng; giữ chữ quanh ảnh khi phát hiện. | [safety.py](../../src/modules/ai/senocr/safety.py), `filter_nontext`, `_picture_caption`, `_wide_picture_core` |
| Tách dòng/nhãn và lọc đường kẻ | **Run-length / projection analysis** + heuristic hình học | Tìm các dải pixel liên tục, khoảng trắng, độ dài/độ dày đường kẻ; tách caption và nhãn ngắn/ngày ở xa. Chỉ cắt đường kẻ rời chữ; phần đếm run ở đây không phải thuật toán run-length smoothing. | `refine_fields`, `trim_heading_rules`, `filter_nontext` |
| Thứ tự đọc | **Geometric reading-order heuristic** | Dùng bounding box, chiều cao dòng và khe cột để chọn header/tên rồi đọc trọn cột trái, cột phải. Bố cục không chắc chắn giữ thứ tự đầu vào. | [ordering.py](../../src/modules/ai/senocr/ordering.py), `order_columns` |
| Nhận dạng chữ | **SenOCR-Vi pretrained** + **greedy decoding** | Model đọc từng crop màu; chọn token theo greedy (`do_sample=False`). Chưa fine-tune; mask phân đoạn không thay thế ảnh màu đưa vào model. | Model/config ghi trong JSON từng lượt thử |
| Giới hạn sinh chữ | **Repeated-token suffix detection** — heuristic bảo vệ | Chặn hậu tố token lặp chu kỳ 1–8, lặp 8 lần; benchmark còn giới hạn 2048 token/120 giây mỗi crop. Kết quả dừng trước EOS được ghi chưa hoàn tất. | `repeated_suffix`; giới hạn suy luận trong cấu hình benchmark |

### Thuật toán chấm điểm — tách khỏi pipeline OCR

- **Levenshtein edit distance**, tính bằng **Wagner–Fischer dynamic programming** và đối chiếu bằng **bit-parallel Levenshtein (bit-vector)**: đếm phép thêm/xóa/thay ký tự hoặc token để tính CER/WER.
- **Unicode NFC normalization**, chuẩn hóa khoảng trắng và bỏ Markdown/bullet trang trí theo cùng quy tắc cho cả nhãn và output; vẫn giữ dấu, hoa/thường, số, dấu câu và thứ tự đọc.
- Hai thuật toán khoảng cách chỉ phục vụ đánh giá. Script benchmark tạm đã xóa sau mỗi đợt; cấu hình, trạng thái và kết quả kiểm chứng nằm trong JSON của [báo cáo chung](../../../CV_OCR/result/README.md).

Pipeline xử lý vùng được ghép tại [pipeline.py](../../src/modules/ai/senocr/pipeline.py), `prepare_regions`. Các heuristic trên vẫn cần kiểm chứng trên CV mới; tên thuật toán không thay thế bằng chứng về độ chính xác.

### Rà soát source sau Lần 17

- `ordering.py`: bỏ hai danh sách trái/phải lưu dư trong tuple ứng viên khe cột; chỉ giữ điểm, độ rộng và vị trí cắt được sử dụng.
- `fields.py`: bỏ biến chiều cao không dùng trong `remove_color_icons`; khi cắt đường kẻ chỉ tìm các cột có foreground, tránh tạo mảng tọa độ hàng không dùng.
- Giữ các helper phân đoạn/lọc/sắp thứ tự và `repeated_suffix` phục vụ chặn sinh lặp. Thư mục script thử tạm không còn file source; chỉ xóa cache rỗng nếu có. Giữ model, nhãn và kết quả lịch sử.

Đã kiểm tra lại 17 CV: **329 crop trùng tọa độ, thứ tự, hash từng pixel RGB và audit với Lần 17**; hash ảnh/nhãn không đổi, bộ phát hiện sinh lặp và Ruff lint/format qua. Đây là dọn mã giữ nguyên hành vi, không chạy OCR/chấm điểm mới và không tạo lượt benchmark mới. Hash source trong JSON Lần 17 vẫn ghi phiên bản trước khi dọn, được giữ nguyên để truy vết.

## Dữ liệu test local

Ảnh và nhãn nằm trong `CV_OCR/` ở workspace: `test001.png` đi cùng `test001.txt`, tương tự cho các mẫu còn lại. Nhãn chỉ dùng đánh giá, không dùng huấn luyện. Metadata, hash và trạng thái từng mẫu nằm trong `CV_OCR/labels.json`.

| Trạng thái | Số lượng |
|---|---:|
| Ảnh / file nhãn cùng tên | 17 / 17 |
| Đã chép đủ phần chữ nhìn thấy | 17 |
| Mẫu độc nhất có nhãn để soát trước chấm | 17: 14 tiếng Việt, 3 tiếng Anh |

Các nhãn được trợ lý đọc ảnh và chép lại; trạng thái **provisional**, chưa được người dùng xác nhận độc lập. Không lấy output SenOCR-Vi làm nhãn. Đã thử OCR trên một số mẫu với các nhãn này; điểm chỉ mang tính đánh giá phát triển, chưa phải kết quả trên ground truth độc lập.

### Quy ước nhãn

Đọc header/tên/vị trí trước, sau đó cột trái từ trên xuống rồi cột phải; trang một cột đọc từ trên xuống. Ghép các dòng xuống hàng do độ rộng bố cục thành đoạn; giữ nguyên từ, dấu, số, tiếng Anh và lỗi chính tả nhìn thấy. Bỏ icon, dấu chấm đầu dòng mang tính trang trí và thanh mức kỹ năng. Khi chấm phải áp dụng cùng quy tắc bullet và khoảng trắng cho dự đoán; không bỏ dấu hoặc sửa chính tả để làm đẹp điểm. Không suy đoán phần bị cắt hay không đọc chắc.

### Mẫu cần chú ý

| Mẫu | Xử lý |
|---|---|
| test009, test012, test020 | CV tiếng Anh: giữ nguyên, báo điểm riêng với tiếng Việt. |
| test011 | Có tiêu đề cuối sidebar nhưng không có nội dung bên dưới trong ảnh; không tự bổ sung. |
| test015 | Ảnh kết thúc trong phần dự án; chỉ chép phần còn nhìn thấy, không bổ sung đoạn tiếp theo. |
| test019 | Giữ nguyên cách viết tên công nghệ/chứng chỉ sai trong ảnh, không tự sửa thành từ đúng. |

Bộ dữ liệu hiện còn 17 ảnh và 17 nhãn, không trùng byte. Đã xóa ảnh/nhãn test006, test007 (nguồn quá nhỏ) và test018 (trùng test017). Giữ nguyên mã các mẫu còn lại để không lệch tham chiếu.

Cần người dùng soát và chốt phiên bản nhãn để xác nhận điểm thử nghiệm. Chưa được coi 17 mẫu này là ground truth đã xác nhận độc lập.

## Báo cáo thử nghiệm chung

### Xử lý bố cục hiện tại

`src/modules/ai/senocr/pipeline.py::prepare_regions` là hàm chuẩn bị vùng cho thử nghiệm offline: tạo mặt nạ tương phản → chia vùng/cột → chia khối quá cao → lọc ảnh → cắt viền đường kẻ rời khỏi tiêu đề → sắp thứ tự đọc. Chia khối trước khi lọc giúp ảnh lộ ra sau khi chia cũng được kiểm tra.

- Với khối chứa cả ảnh và chữ: tìm dải ảnh liên tục và giữ riêng các dòng chữ tách khỏi ảnh; chỉ loại phần ảnh. Khối không đủ chắc chắn được giữ lại. Audit lưu `source_bbox`, `retained_text_boxes` và phần bị loại.
- Với nền tối: cho phép khe cột hẹp có ít nhiễu, yêu cầu hai phía có đủ nội dung và bảo vệ header trải ngang. Padding crop bị giới hạn tại ranh giới cột để tránh chồng chữ.
- Tên/chức danh dưới chân dung có thể được chọn làm header theo kích thước dòng chữ. Cột được đọc trọn từ trên xuống; chưa hỗ trợ chắc chắn mọi bố cục nhiều cột.
- Ảnh trong nền đệm rộng: tìm lõi có nhiều mức sáng theo cột, chỉ dùng bộ lọc ảnh hiện có nếu lõi gọn và phần bên ngoài không có foreground (bỏ qua bốn pixel biên crop). Phát hiện chữ bên ngoài thì giữ crop; đây vẫn là heuristic, không phải nhận diện khuôn mặt.
- Tiêu đề kèm đường kẻ: chỉ cắt biên khi đường kẻ rất mỏng và có khoảng trắng tách khỏi toàn bộ chữ; giữ nguyên nếu còn chữ phía bên kia. Audit `heading_rule_audit` lưu crop trước/sau; không sửa pixel chữ.
- Nhãn/ngày ở xa: cho phép tách nhãn ngắn trong hàng rất thấp khi khoảng trắng đủ lớn. Điều kiện mới giới hạn nhãn dưới 10% bề rộng trang để tránh tách rộng hơn cần thiết; không dùng regex ngày hoặc tên chức danh để chọn crop.

Các quy tắc chỉ dùng hình học/ảnh, không đọc nhãn hoặc mã CV. Pipeline này hiện được service OCR gọi từ parser extract; các đoạn dưới mô tả lịch sử thử nghiệm trước khi tích hợp. Kết quả hồi quy và lỗi còn lại ghi trong báo cáo chung bên dưới.

Lần 13 đã kiểm tra 14 CV tiếng Việt: 43 crop OCR mới của test016/test019 đạt EOS; 216 crop giống từng pixel được replay cho 12 CV còn lại, điểm không đổi. CER test016 giảm 2,01% → 0,60%; test019 giảm 32,81% → 0,75%. Khi đó vẫn còn bỏ dòng chức danh ở test016 và sinh chữ thừa từ dải viền hẹp ở test019; đã xử lý tiếp ở Lần 14, không thay nhãn/cách chấm.

Lần 14 đã xử lý hai lỗi trên: tách 2–3 dòng caption ngắn có khoảng trắng rõ; loại viền có padding chỉ khi gần như toàn bộ nét nằm trên đường liên tục chạy suốt crop. Chữ cạnh viền và chữ dọc đứt nét được giữ. test016 lấy lại chức danh, CER còn 0,13% (vẫn sai dấu trong tên); test019 hết chữ thừa từ viền, CER còn 0,20%. Hồi quy cùng 14 mẫu: chỉ 2 crop thay đổi chạy OCR mới, 257 crop replay; 12 mẫu khác giữ nguyên điểm. Hướng tiếp theo: chốt nhãn độc lập và thử trên CV mới chưa dùng để điều chỉnh thuật toán, trước khi kết luận tổng quát hoặc nối vào API.

Rà soát riêng output Lần 14 với nhãn provisional: tên khớp 12/14 (test002/test016 sai dấu), chức danh 14/14, tập chuỗi email 14/14. Đây chưa phải đánh giá API extract hay kiểm chứng email gửi được; chưa kiểm tra số điện thoại. Chi tiết nằm trong báo cáo chung và `critical_field_audit` của JSON Lần 14. Hiện đã dùng hết 14 CV tiếng Việt local; cần thêm mẫu tiếng Việt mới để đánh giá tổng quát.

Lần 15 chạy mới ba CV tiếng Anh, giữ code/tham số Lần 14, báo riêng với tiếng Việt: test012 CER/WER 0,30%/1,38%; test020 0,31%/1,22%. test009 có 22/23 crop EOS, một crop tiêu đề kèm đường kẻ bị chặn sinh lặp nên không chấm toàn CV; vùng ảnh/banner rộng còn sinh chữ thừa. Tổng 70 crop mới, 69 EOS; kiểm tra độc lập điểm/crop/hash qua. Khi đó test020 vẫn thiếu INTERN ở crop chứa cả tiêu đề và ngày. Giữ output lỗi; không gộp điểm chỉ từ mẫu thành công để đại diện cả ba. Các lỗi này đã xử lý tiếp ở Lần 16–17.

Lần 16 kiểm tra 17 mẫu: 9 crop mới đạt EOS, 321 replay. test009 hoàn tất (CER/WER 0,24%/1,49%); test020 lấy lại INTERN (0,11%/1,01%). Có tăng một lỗi gạch nối ở test019 khi tách dòng nhãn dài. Lần 17 thu hẹp điều kiện nhãn ngắn, chuẩn bị lại 17 mẫu và chấm bằng hai thuật toán độc lập: 0 crop mới/329 replay. Cả 14 CV tiếng Việt giữ nguyên điểm Lần 14, ba mẫu EN giữ điểm Lần 16; hash/pixel/thứ tự/nguồn cache được kiểm tra. JSON/text từng lượt vẫn giữ, script tạm được xóa. Cấu hình hiện tại vẫn là thử nghiệm offline; cần thêm CV tiếng Việt mới và chốt nhãn độc lập trước tích hợp API, chưa fine-tune.

Tất cả lượt thử SenOCR-Vi hiện có được tổng hợp trong **[một bảng báo cáo](../../../CV_OCR/result/README.md)**: cách xử lý, CER/WER, thời gian, lý do lỗi và hướng tiếp theo. Các lượt mới bổ sung vào cùng file, không tạo tài liệu báo cáo riêng cho từng lần. JSON/text được giữ để truy vết.
