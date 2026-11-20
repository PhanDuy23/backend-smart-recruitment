# Kế hoạch dashboard theo role

Mục tiêu: **Phát hiện vấn đề → giải thích có bằng chứng → đề xuất → xử lý → cập nhật số liệu**.

| Role | Trọng tâm | AI dự kiến |
|---|---|---|
| HR Manager | Phiên sắp/quá hạn, CV tồn, khối lượng công việc HR | Giải thích cảnh báo, đề xuất điều phối |
| HR | Công việc cần xử lý trong các phiên phụ trách | Tóm tắt việc ưu tiên và lý do |
| HM | JD, tiến độ phiên và hồ sơ cần xem xét | So sánh CV với JD có bằng chứng |
| Interviewer | Lịch/hồ sơ được phân công, chuẩn bị phỏng vấn | Tóm tắt CV–JD, gợi ý câu hỏi |

## Thứ tự triển khai

| Bước | Nội dung | Trạng thái |
|---|---|---|
| 1 | BE HR Manager: KPI, cảnh báo luật, workload, danh sách CV | Đã có — [API](hr-manager.md) |
| 2 | Kiểm tra số liệu và dashboard HR Manager | Tiếp theo |
| 3 | Gemini giải thích cảnh báo từ số liệu BE, có cache/fallback | Chưa triển khai |
| 4 | Mở rộng HR → HM → Interviewer theo dữ liệu nghiệp vụ sẵn có | Chưa triển khai |

BE tính số liệu và kiểm tra quyền; luật phát hiện cảnh báo; Gemini diễn giải/đề xuất, không tự duyệt CV hoặc thực hiện hành động. Chưa cần train model.

Giao diện: 3–4 KPI, công việc chính, biểu đồ cần thiết và insight gọn; ưu tiên chữ dễ đọc và thao tác thật.

Giới hạn: ACCEPTED chưa phải hired; lịch rảnh chưa phải lịch phỏng vấn xác nhận. Chưa dùng KPI offer, time-to-fill hoặc thời gian chuyển vòng khi dữ liệu chưa đủ.
