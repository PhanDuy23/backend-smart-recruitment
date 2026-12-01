# Notification realtime BE

## Luồng

Tổng kết phục vụ báo cáo: [implementation-report.md](notifications/implementation-report.md). API và danh sách sự kiện: [README.md](notifications/README.md).

Thay đổi nghiệp vụ và notification được lưu cùng transaction. Sau outer commit, BE phát tín hiệu tới các socket của đúng người nhận. Rollback, rollback savepoint, đóng session và insert trùng không phát lại. DB là nguồn dữ liệu chính; WebSocket là tín hiệu để FE tải lại dữ liệu qua REST.

## Giao thức cho FE

Kết nối `ws://localhost:8000/api/v1/notifications/ws`. Trong vòng 5 giây gửi frame text JSON:

```json
{"type":"auth","access_token":"<access token từ login>"}
```

Token đi trong frame, không đưa vào URL. BE trả `{"type":"notification.connected","data":{}}` sau khi xác thực. Khi đó FE gọi API danh sách và unread-count.

| Thông điệp từ BE | Xử lý FE |
| --- | --- |
| notification.connected | Đồng bộ danh sách và unread-count qua REST |
| notification.created | data.id và data.event_type; refresh dữ liệu qua REST |
| notification.read | data.id khi đọc một mục, data rỗng khi read-all; đồng bộ badge/danh sách |
| ping | Kiểm tra kết nối mỗi 25 giây; client có thể gửi text pong |

FE cần gộp các yêu cầu refresh dồn dập, reconnect với backoff/jitter và luôn đồng bộ REST sau reconnect. Đồng bộ thêm khi mở danh sách hoặc quay lại tab để bù tín hiệu bị lỡ. Không dùng số sự kiện socket làm unread-count. Đăng xuất phải đóng socket và xóa dữ liệu của user cũ.

## Quyền và xử lý kết nối

- Dùng JWT access token hiện có, không nhận user ID từ client để chọn người nhận.
- Origin đối chiếu CORS allowlist; client không phải trình duyệt có thể không gửi Origin nhưng vẫn cần token.
- Token kiểm tra trước mỗi lần gửi và khi nhận message; tài khoản bị khóa/xóa kiểm tra theo chu kỳ 25 giây.
- Thiếu/sai/hết hạn token hoặc tài khoản không hợp lệ: close 4401. FE lấy token hợp lệ qua luồng auth trước khi mở lại socket.
- Origin bị từ chối trước handshake: HTTP 403. Lỗi nội bộ: 1011. BE tắt: 1012. Socket quá chậm: 1013. Message sau auth quá lớn: 1009.
- Frame auth tối đa 8192 ký tự; frame client sau auth tối đa 1024 ký tự. Thời gian chờ gửi tối đa 5 giây gồm cả chờ khóa socket.
- Gửi song song giữa các socket; lỗi một socket không chặn socket khác. Tối đa 1024 task realtime; quá tải bỏ tín hiệu, ghi log, dữ liệu vẫn lưu DB.
- Đánh dấu đã đọc lưu DB trước rồi phát read tới các tab. HTTP response không chờ socket chậm.

## Sự kiện và người nhận hiện có

| Sự kiện | Người nhận |
| --- | --- |
| Gửi JD | HR Manager |
| Hoàn thiện/duyệt/từ chối/yêu cầu sửa JD | Người tạo JD |
| Mở/phân công/đổi HR/đóng phiên | HR phụ trách, HR cũ khi bỏ phân công, Hiring Manager theo sự kiện |
| CV mới, OCR lỗi/cần kiểm tra | HR phụ trách; HR Manager nếu chưa có HR |
| Kết quả CV, tạo/đổi/hủy lịch | HR phụ trách và Hiring Manager |
| Thay đổi lịch rảnh gắn phiên | HR phụ trách và Hiring Manager |
| Email ứng viên lỗi | HR phụ trách; HR Manager nếu chưa có HR |

Loại actor khỏi danh sách nhận, bỏ tài khoản inactive/đã xóa, gộp trùng người nhận theo ID và role. Admin không tự động nhận mọi sự kiện. Khi mở tài nguyên, API nghiệp vụ vẫn phải kiểm tra quyền hiện tại.

## Kết quả local ngày 2026-12-01

Chạy server Uvicorn loopback với HTTP/WebSocket thật, SQLite file tạm, Dishka DI, repository user, publisher và service thật. Dùng JWT ký bằng khóa kiểm tra riêng; không dùng DB dự án hoặc dịch vụ ngoài.

- Đạt: token sai/hết hạn, tài khoản inactive/đã xóa và Origin sai bị từ chối.
- Đạt: đúng người nhận, gộp trùng ID/role, loại actor và admin không liên quan; hai tab cùng user nhận, user khác không nhận.
- Đạt: không gửi trước commit hoặc khi rollback, không phát lại sự kiện trùng; savepoint rollback loại sự kiện, savepoint commit đợi outer commit.
- Đạt: đóng rồi tái sử dụng session không phát sự kiện transaction cũ.
- Đạt: REST list/unread/read/read-all, lọc chưa đọc, cross-user trả 404, cutoff tương lai trả 422.
- Đạt: đồng bộ read giữa hai tab, giữ lịch sử sau reconnect qua REST.
- Đạt: hết hạn token chặn gửi ngay, heartbeat hoạt động, khóa tài khoản đóng socket theo chu kỳ kiểm tra. Kiểm chứng heartbeat dùng chu kỳ rút ngắn trong tiến trình kiểm chứng.
- Đạt: shutdown đóng socket 1012 và dọn manager; socket chậm đóng 1013 trong khi socket khỏe vẫn nhận ngay.

SQLite local chưa chứng minh hành vi trên PostgreSQL. Các kiểm tra xác nhận module notification và hợp đồng tích hợp, chưa chạy xuyên suốt mọi màn hình ATS.

## Giới hạn và bước tiếp theo

Manager chạy trong một process BE. Nhiều worker/instance hoặc worker nền tách process cần broker như Redis Pub/Sub. Tín hiệu socket là best effort; DB giữ lịch sử.

Lịch phỏng vấn trên CV hiện là text, chưa có quan hệ phân công interviewer: chưa thể gửi đúng thông báo phân công cho Technical Interviewer. Cần model lịch/phân công trước, không suy đoán từ người đăng lịch rảnh. Offer cũng chưa có module BE riêng để gắn sự kiện.

Bước tiếp theo: tích hợp FE theo giao thức trên. Chưa sửa FE trong đợt này.
