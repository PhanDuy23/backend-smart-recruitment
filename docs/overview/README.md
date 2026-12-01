# Tổng quan dự án

Thư mục này tập hợp tài liệu ở **cấp toàn hệ thống** của đồ án tốt nghiệp Hệ thống tuyển dụng thông minh. Tài liệu chi tiết của từng module nằm ở các thư mục cùng cấp trong `docs/`.

| Tài liệu | Nội dung |
| --- | --- |
| [Khởi tạo Admin đầu tiên](bootstrap-admin.md) | Lệnh tạo tài khoản quản trị, nhập mật khẩu ẩn và kiểm tra tránh tạo trùng. |
| [Tổng quan đồ án Smart CV Search Engine](project-overview.md) | Bài toán, yêu cầu chức năng và phi chức năng, kiến trúc dự kiến, kế hoạch 8 tuần và nghiệm thu. |
| [Tổng quan nghiệp vụ](business.md) | Bối cảnh, đối tượng sử dụng, phạm vi dữ liệu và các luồng nghiệp vụ dự kiến. |
| [Thiết kế cơ sở dữ liệu](database-design.md) | Mô hình dữ liệu mục tiêu, 15 bảng, quan hệ và các điểm cần làm rõ. |

Tài liệu chi tiết hiện có: [AI](../ai/business.md), [xác thực](../authen/business.md), [JD & tuyển dụng](../jd/README.md), [phiên tuyển dụng](../recruitment-sessions/api.md), [lịch rảnh HR/Interviewer](../availability/api.md), [tiếp nhận Gmail](../email-cv/sync.md). Quy ước kỹ thuật dùng chung nằm trong [docs/shared](../shared/conventions.md).

> Các tài liệu tổng quan mô tả định hướng và thiết kế mục tiêu. Trạng thái đã triển khai cần được đối chiếu với mã nguồn và được ghi rõ tại từng tài liệu.

Thông báo công việc giữa các vai trò: [API, luồng phát và người nhận](../notifications/README.md).

Kết quả triển khai BE notification và WebSocket, dùng cho báo cáo: [Tổng kết triển khai thông báo nội bộ](../notifications/implementation-report.md).

## Quyết định nghiệp vụ mới

- [JD-FLOW-001 — Tạo và hoàn thiện JD](../jd/business.md): HM hoàn thiện chuyên môn → HR bổ sung thông tin → HR Manager duyệt → HR đăng tuyển. Dùng luồng này thay phần tạo JD cũ có bước gửi HM xác nhận lại.


