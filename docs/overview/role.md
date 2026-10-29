# Vai trò trong hệ thống ATS

Hệ thống có 5 vai trò nội bộ. Đây là vai trò nghiệp vụ mục tiêu, chưa phản ánh đầy đủ các role đã triển khai trong code/database.

| Vai trò | Chức năng chính |
| --- | --- |
| **Admin** | Quản lý tài khoản, cấp quyền, cấu hình hệ thống và tích hợp Gmail. Không mặc định có quyền phê duyệt nghiệp vụ tuyển dụng. |
| **HR Manager — Trưởng bộ phận tuyển dụng** | Kiểm tra yêu cầu tuyển dụng; phân công HR phụ trách; giám sát tiến độ, chỉ tiêu và báo cáo; kiểm soát quy trình, mẫu email/Offer; phê duyệt yêu cầu và Offer trong thẩm quyền được giao. |
| **HR / Recruiter — Nhân viên tuyển dụng** | Hoàn thiện JD, đăng tuyển; quản lý CV nhận qua email, sàng lọc với hỗ trợ AI; đặt lịch phỏng vấn; tổng hợp kết quả, lập và gửi Offer sau phê duyệt; theo dõi tiếp nhận nhân sự và Talent Pool. |
| **Hiring Manager (HM) — Quản lý bộ phận có nhu cầu tuyển** | Tạo yêu cầu tuyển dụng; xác nhận JD và tiêu chí chuyên môn; xem kết quả phỏng vấn, đề xuất tuyển hoặc yêu cầu phỏng vấn bổ sung; chịu trách nhiệm quyết định chuyên môn. |
| **Technical Interviewer — Người phỏng vấn kỹ thuật** | Xem lịch và hồ sơ được phân công; thực hiện phỏng vấn kỹ thuật; chấm điểm, ghi nhận xét và đề xuất kết quả cho HM. |

## Phân chia quyền phê duyệt

- **HM:** xác nhận yêu cầu và kết quả chuyên môn.
- **HR Manager:** kiểm tra quy trình, điều kiện tuyển dụng và duyệt yêu cầu/Offer trong thẩm quyền.
- **HR / Recruiter:** chuẩn bị, trình duyệt và thực hiện sau khi được duyệt.
- **Approver** là quyền được giao theo từng nghiệp vụ, không tách thành role riêng. Phê duyệt ngân sách/chỉ tiêu vượt thẩm quyền cần chuyển cấp có thẩm quyền theo chính sách doanh nghiệp.
- Không mặc định người tạo yêu cầu được tự phê duyệt yêu cầu của mình. Mỗi người chỉ truy cập dữ liệu và thực hiện hành động trong phạm vi được cấp quyền.

## Ứng viên

**Candidate không có role đăng nhập hệ thống.** Ứng viên gửi CV qua email; hệ thống tiếp nhận để HR quản lý. Phản hồi lịch phỏng vấn và Offer được trao đổi qua email, HR ghi nhận kết quả trên hệ thống.

## Luồng phối hợp chính

HM tạo yêu cầu → HR Manager kiểm tra và phân công → HR triển khai tuyển dụng → Technical Interviewer phỏng vấn, đánh giá → HM đề xuất tuyển → HR lập Offer → HR Manager duyệt trong thẩm quyền → HR gửi Offer và theo dõi tiếp nhận.

> Cập nhật 28/10/2026: Phần tạo/hoàn thiện JD áp dụng [JD-FLOW-001](../jd/business.md): HM hoàn thiện chuyên môn → HR bổ sung thông tin → HR Manager duyệt → HR đăng tuyển; chưa có bước gửi lại HM xác nhận.


