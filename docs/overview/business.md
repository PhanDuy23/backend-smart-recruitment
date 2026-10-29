# Tổng quan nghiệp vụ Smart Recruitment

Hệ thống phục vụ một doanh nghiệp với dữ liệu tuyển dụng dùng chung; quyền truy cập theo vai trò và phân công.

Luồng mục tiêu gồm: HM tạo yêu cầu → HR hoàn thiện JD và trình duyệt → đăng tuyển → nhận CV đa nguồn → AI trích xuất/so khớp và HR sàng lọc → phỏng vấn/đánh giá → HM quyết định chuyên môn và HR kiểm tra điều kiện → duyệt/gửi Offer → phản hồi → tiếp nhận → xác nhận làm việc thực tế → cập nhật chỉ tiêu và đóng vị trí.

Ứng viên có thể có nhiều CV và ứng tuyển nhiều vị trí. Trạng thái tuyển dụng thuộc từng hồ sơ ứng tuyển. Người gửi CV qua email không bắt buộc có tài khoản nội bộ. Chấp nhận Offer chưa được tính là tuyển thành công cho đến khi xác nhận bắt đầu làm việc.

Mã nguồn đã đăng ký health check, CRUD users, upload/trích xuất và danh sách CV. Các nhóm nghiệp vụ mới cần tiếp tục thiết kế và triển khai.

Xem [tổng quan đồ án](project-overview.md) để biết 14 bước, vai trò, quy tắc và lộ trình; xem [database](database-design.md), [AI](../ai/business.md), [xác thực](../authen/business.md).

> Cập nhật 28/10/2026: Phần tạo/hoàn thiện JD áp dụng [JD-FLOW-001](../jd/business.md): HM hoàn thiện chuyên môn → HR bổ sung thông tin → HR Manager duyệt → HR đăng tuyển; chưa có bước gửi lại HM xác nhận.


