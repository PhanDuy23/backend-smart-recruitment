# Thống kê Dashboard HR Manager

`GET /api/v1/dashboard/hr-manager/analytics?period=month`

Chỉ role `HR_MANAGER`. `period` nhận `week | month | year`. Mốc lịch theo Asia/Ho_Chi_Minh, đầu tuần là thứ Hai. Tuần/tháng gom ngày, năm gom tháng, tính đến hiện tại.

| Trường | Ý nghĩa |
|---|---|
| activity | Đếm CV theo ngày tạo bản ghi, loại CV đã xóa mềm |
| offers | Đếm Offer theo ngày tạo, loại Offer thuộc CV đã xóa mềm |
| states | Phân bố trạng thái hiện tại của toàn bộ CV chưa xóa |
| generated_at, start, timezone, bucket | Thời điểm đọc, bắt đầu kỳ, múi giờ và đơn vị gom |

Biểu đồ hoạt động dùng kỳ đã chọn. KPI, SLA, nhóm công việc và phân công HR hiển thị hiện trạng. KPI phiên đã đóng đếm trạng thái CLOSED. Số CV tiếp nhận được hiển thị riêng với chỉ tiêu nhân sự.

API thực hiện truy vấn tổng hợp chỉ đọc trên bảng hiện có. Trạng thái hiện tại không cung cấp lịch sử chuyển vòng để tính phễu chuyển đổi.

## Nhóm công việc trên Tổng quan

`GET /api/v1/dashboard/hr-manager/workload`, chỉ HR Manager. Trả `tasks` gồm `kind`, `label`, `count`, `priority`, `destination`.
Đếm số JD hoặc số phiên theo nhóm: hoàn thiện/phê duyệt JD, phân công HR, hạn phiên, hàng chờ CV, email lỗi/chưa xác định và Offer. Không cộng thành số ứng viên.
Điều hướng trực tiếp tới JD/phiên/Offer. Hai API chỉ đọc dữ liệu, không dùng Gemini hoặc trợ lý AI, không thêm bảng/migration.

## Kiểm chứng sau khi gỡ trợ lý cũ — 11/12/2026

- Xóa module trợ lý, router/DI, prompt/schema, rate-limit riêng, panel/tab/API client, test và tài liệu cũ chỉ phục vụ trợ lý. Giữ thống kê Tổng quan trong module Dashboard độc lập.
- Giữ nguyên mã nguồn Gemini Client, CV Extraction, CV Scoring, Semantic Search và các module tuyển dụng. Không xóa dữ liệu, không sửa model/migration/schema DB.
- 8 kiểm thử Dashboard/phân quyền/router đạt; Ruff phần thay đổi đạt. Frontend TypeScript/build và 46 kiểm thử hiện có đạt.
- Trình duyệt với tài khoản demo HM/HRM/HR: Tổng quan hoạt động, không còn tab/panel hoặc request trợ lý; link cũ trở về Tổng quan. API trợ lý đã trả 404, hai API Dashboard mới trả 200 cho HRM.
- Bộ kiểm thử BE mở rộng: 147 passed, 8 failed, 13 errors. Các lỗi nằm trong bộ test CV/AI không sửa ở đợt này: thiếu fixture `cv_repo`, fixture thiếu `scoring_orchestrator`, enum `SkillType.TECHNICAL` cũ và kỳ vọng validate ngày dự án. Không coi toàn bộ test BE đã sạch.
