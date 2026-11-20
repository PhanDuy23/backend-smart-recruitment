# Dashboard HR Manager — BE

Chỉ role `hr_manager` được truy cập. Không thêm bảng DB. Cảnh báo tính bằng quy tắc; Gemini hỗ trợ giải thích khi người dùng yêu cầu.

## API

Tiền tố `/api/v1/hr-manager/dashboard`, dùng Bearer token. Response: `{ "success": true, "data": ... }`.

| Method | Endpoint | Chức năng | Query |
|---|---|---|---|
| GET | `/overview` | KPI JD, phiên, CV, lỗi email | upcoming_days, screening_age_hours |
| GET | `/alerts` | Phiên có cảnh báo và đề xuất xử lý | page, page_size, upcoming_days, screening_age_hours, kind |
| GET | `/workload` | Khối lượng công việc từng HR | page, page_size, screening_age_hours |
| GET | `/pending-cvs` | Danh sách CV chờ xử lý | page, page_size, screening_age_hours, session_id, hr_id, aged_only |
| POST | `/insights` | Giải thích cảnh báo bằng Gemini | JSON body: upcoming_days, screening_age_hours |

## Nhận định AI

- Dùng `EXTRACTION__API_KEY` và `EXTRACTION__MODEL` hiện có, không train model.
- Phân tích tối đa 5 phiên ưu tiên; trả `sampled_sessions` và `total_alert_sessions` để phân biệt mẫu/toàn bộ.
- Chỉ gửi mã phiên, loại cảnh báo, số CV và đề xuất theo quy tắc; không gửi tên/email ứng viên, HR hay nội dung CV.
- `findings`: evidence_id, session_id, kind, severity, pending_cvs, aged_pending_cvs, explanation, recommendation. Recommendation giữ từ BE; explanation do AI viết.
- `source`: GEMINI hoặc RULE_BASED. AI lỗi/timeout/thiếu key/sai mã dẫn chứng: trả gợi ý theo quy tắc, `fallback_reason=AI_UNAVAILABLE`.
- Cache RAM 5 phút theo dữ liệu + ngưỡng; tối đa 64 mục/process, chống gọi trùng đồng thời. Dữ liệu đổi tạo khóa mới; restart xóa cache. Không gọi AI khi không có cảnh báo, không retry tự động.
- Kiểm tra: cache đồng thời, loại thông tin cá nhân, từ chối dẫn chứng lạ, fallback và không có cảnh báo đều đạt; không gọi Gemini thật trong test.
- Kiểm tra tích hợp local: API trả 200; Gemini có lúc timeout nên trả RULE_BASED. Với gemini-2.5-flash tắt thinking cho tác vụ giải thích ngắn. Sau khi thêm endpoint cần restart BE nếu tiến trình chưa nạp route mới.

| Query | Mặc định | Giới hạn |
|---|---|---|
| page / page_size | 1 / 20 | page ≥ 1, page_size ≤ 100 |
| upcoming_days | 3 | 1–30 ngày |
| screening_age_hours | 48 | 1–720 giờ, tính từ ngày tạo CV |
| session_id / hr_id | Không lọc | UUID |
| aged_only | false | Chỉ CV tạo trước ngưỡng giờ |
| kind | Tất cả | Loại cảnh báo bên dưới |

## KPI `/overview`

| Trường | Ý nghĩa |
|---|---|
| jds_pending_completion | JD chờ hoàn thiện |
| sessions.open | Phiên đang mở |
| sessions.sla_overdue / sla_due_soon | Phiên quá / sắp đến SLA |
| sessions.intake_deadline_passed | Phiên mở nhưng đã hết hạn nhận CV |
| sessions.unassigned | Phiên mở chưa có HR |
| cvs.total / new_last_7_days | CV còn hiệu lực / tạo trong 7 ngày gần nhất |
| cvs.pending_screening / aged_pending_screening | CV chờ sàng lọc / tạo trước ngưỡng giờ |
| cvs.extraction_failed / extraction_review_required | CV lỗi extract / cần kiểm tra kết quả |
| cvs.draft_cvs | CV DRAFT trong phiên mở |
| emails.failed / unknown | Thư gửi lỗi / chưa xác định kết quả |

CV chờ sàng lọc: status DRAFT/ACTIVE, extract COMPLETED, phiên OPEN; loại intake INVALID hoặc screening đã có kết quả ở bản nhập mới nhất. Đếm theo CV, gồm upload và Gmail; không nhân theo số file. Loại CV ARCHIVED, CV/ứng viên đã xóa. Các nhóm KPI có thể giao nhau.

## Loại cảnh báo `kind`

| Giá trị | Ý nghĩa |
|---|---|
| sla_overdue / sla_due_soon | Quá / sắp đến SLA |
| intake_deadline_passed / intake_deadline_soon | Hết / sắp hết hạn nhận CV |
| unassigned / hr_unavailable | Chưa có HR / HR phụ trách không còn khả dụng |
| screening_backlog | Có CV chờ xử lý tạo trước ngưỡng giờ |

Chỉ cảnh báo phiên OPEN. SLA và hạn nhận CV là hai mốc riêng. Đề xuất theo quy tắc, chưa phân tích nguyên nhân bằng AI.

## Response danh sách

| API | Trường chính của mỗi item |
|---|---|
| alerts | session_id, intake_code, position, assigned_hr_id, hr_name, sla_due_at, application_deadline, pending_cvs, aged_pending_cvs, alerts[{kind, severity, recommendation}] |
| workload | hr_id, hr_name, email, is_active, open_sessions, pending_cvs, aged_pending_cvs |
| pending-cvs | cv_id, session_id, assigned_hr_id, full_name, email, created_at, position |

Danh sách trả items/total/page/page_size. Với alerts, total là số phiên, không phải số cảnh báo. Response có generated_at và ngưỡng phân tích; thời gian xử lý UTC, hiển thị Asia/Ho_Chi_Minh.

Lưu ý: tuổi CV không phải thời gian nằm trong vòng; khối lượng không phải điểm hiệu suất HR; không dùng ACCEPTED để tính hired. CV chưa có HR vẫn nằm trong tổng nhưng không thuộc hàng HR nào trong workload.

Lỗi: 401 chưa đăng nhập, 403 sai role, 422 query không hợp lệ. Đã qua 215 test BE (gồm 5 test dashboard), kiểm tra truy vấn chỉ đọc trên PostgreSQL; file test tạm đã xóa.
