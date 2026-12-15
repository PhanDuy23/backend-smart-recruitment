# Đo độ chính xác trích xuất CV (AI extract accuracy)

Tài liệu mô tả quy trình đánh giá độ chính xác pipeline trích xuất CV trong hệ thống, dùng cho thử nghiệm luận văn (~30 mẫu) và vận hành nội bộ.

## Ý tưởng

| Vai trò | Dữ liệu | Ghi chú |
|---------|---------|---------|
| **Prediction (AI)** | `cvs.extraction_baseline_json` | Snapshot **lần extract thành công đầu tiên**, không đổi khi HR sửa profile |
| **Ground truth (người)** | Profile hiện tại trong DB (candidate, work, education, …) | HR đọc file CV gốc và chỉnh qua UI/API cho đúng |

So sánh hai nguồn → metric field accuracy và F1 theo từng section (work, education, project, …).

`cv_structured_json` vẫn là snapshot enriched phục vụ scoring; **không** dùng làm baseline đánh giá vì thiếu nhiều section và đã qua enrichment khác baseline chuẩn hóa.

## Quy trình thực hiện (30 CV)

### 1. Chuẩn bị bộ CV

- Khoảng **30 file** đa dạng: PDF text, PDF scan/OCR, DOCX, tiếng Việt/Anh, junior/senior.
- Tạo **phiên tuyển dụng** riêng cho thử nghiệm (tránh lẫn dữ liệu production).

### 2. Upload và chờ extract

- Upload qua luồng hiện tại (`/api/v1/cvs/upload` hoặc `upload-async`).
- Đợi `processing_status = COMPLETED` (hoặc theo dõi `GET /api/v1/cvs/files/{file_id}/extraction`).
- Sau bước này, hệ thống tự ghi `extraction_baseline_json` **một lần** (nếu cột đang NULL).

**Lưu ý:** Không re-extract cùng CV nếu muốn giữ baseline ban đầu. Re-extract không ghi đè baseline đã có.

### 3. Hiệu chỉnh thủ công (ground truth)

- Mở từng CV, đối chiếu với **file PDF/DOCX gốc** (ưu tiên đọc file, không chỉ nhìn JSON AI).
- Sửa profile: `PATCH /api/v1/cvs/{id}` (partial update) hoặc UI tương ứng.
- Ghi chú lỗi điển hình (OCR, thiếu ngày, nhầm công ty) để làm mục *error analysis* trong báo cáo.

### 4. Chạy đo accuracy

**Một CV:**

```http
GET /api/v1/cvs/{cv_id}/extraction-accuracy
```

**Cả phiên (tổng hợp ~30 CV):**

```http
GET /api/v1/cvs/extraction-accuracy?recruitment_session_id={session_uuid}&months_tolerance=2
```

Các endpoint trên **không yêu cầu đăng nhập** (public).

`months_tolerance` (0–12, mặc định **2**): lệch cho phép khi so `total_months_of_experience` (exact vs tolerance).

### 5. Đọc kết quả

**Một CV** (`GET .../cvs/{id}/extraction-accuracy`): `field_groups` theo 3 nhóm + `sections` / `scalar_fields` chi tiết.

**Cả phiên — dashboard cho biểu đồ** (`GET .../extraction-accuracy?recruitment_session_id=`):

| Khối | Dùng để vẽ |
|------|------------|
| `overall.mean_field_accuracy` | KPI tổng |
| `dashboard.identity_contact.fields[]` | Cột email, SĐT, LinkedIn… (`accuracy`, `per_cv[]`) |
| `dashboard.experience_time.fields[]` | Tổng tháng KN: `exact_match_rate`, `tolerance_match_rate`, `mean_absolute_error` |
| `dashboard.experience_time.work_fields[]` | Công ty, vị trí, ngày (theo cặp KN đã ghép) + `missed_entities` / `extra_entities` |
| `dashboard.skills_education_cert_lang.lists.{skills,projects,...}` | **P/R/F1** + `mean_spurious_rate` (dư/bịa) + `per_cv[]` |
| `dashboard.per_cv_summary[]` | Radar / heatmap theo CV |
| `dashboard.per_cv_detail[]` | Drill-down từng CV |
| `per_cv[]` | Danh sách báo cáo đầy đủ từng CV |

Ba nhóm field:

1. **Định danh & liên hệ** — exact match.
2. **Kinh nghiệm & thời gian** — tổng tháng (tolerance), entity work (P/R/F1 + field trong cặp).
3. **Kỹ năng, học vấn, chứng chỉ, ngôn ngữ** — set P/R/F1 theo tên (skill/name, education/institution), `spurious_items` / `missed_items`.

## Metric và chuẩn hóa

- Chuỗi: trim, lower, bỏ dấu tiếng Việt.
- Ngày: so khớp theo `YYYY-MM` (chấp nhận lệch ngày trong cùng tháng trên CV).
- **Tổng tháng KN:** `exact_match` và `tolerance_match` (±`months_tolerance` tháng).
- Danh sách: ghép cặp entity (work, project, …) **và** set P/R/F1 theo tên cho skills/projects/certificates/educations/languages; `spurious_rate` = tỷ lệ mục AI thừa không có trong GT.
- Không tính: `note`, lịch PV, `depth_evaluation`, điểm scoring, embedding (field hệ thống / HR-only).

## Migration và CV cũ

Chạy migration `p07_extraction_baseline` trước khi upload bộ đánh giá.

CV đã extract **trước** khi deploy tính năng này **không có** baseline → API trả `has_baseline: false`. Cách xử lý:

- Upload lại vào phiên thử nghiệm mới, **hoặc**
- Chấp nhận loại khỏi bộ 30 mẫu.

## Hạn chế methodology (nên ghi trong báo cáo)

- Một người annotate → không có inter-annotator agreement (nên double-check 5–10 CV nếu có điều kiện).
- Baseline = output pipeline (LLM + map DB), không tách riêng từng tầng OCR/Gemini.
- 30 mẫu: đủ pilot; nên stratify theo định dạng file khi trình bày bảng kết quả.

Đo **chấm điểm / xếp hạng theo JD** là luồng riêng: xem [scoring-ranking-evaluation.md](./scoring-ranking-evaluation.md).

**Frontend:** contract API và gợi ý map biểu đồ → [extraction-accuracy-frontend.md](./extraction-accuracy-frontend.md).

## Kiến trúc code

| Thành phần | File |
|------------|------|
| Ghi baseline lúc extract | `upload_and_extract_cv.py` |
| Serialize baseline | `application/services/extraction_baseline.py` |
| So sánh & aggregate | `application/services/extraction_accuracy.py` |
| Use case | `application/use_cases/get_extraction_accuracy.py` |
| API | `presentation/api/extraction_accuracy.py` |
| Cột DB | `cvs.extraction_baseline_json` |

## Test unit

```bash
uv run pytest tests/cv/extraction_accuracy_test.py -q
```

Không gọi Gemini; kiểm tra logic ghép cặp và tính metric.