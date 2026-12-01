# Tổng kết triển khai Backend thông báo nội bộ

Ngày cập nhật: **01/12/2026**. Phạm vi: Backend Smart Recruitment và kiểm chứng local.

## 1. Mục tiêu

Chức năng thông báo giúp người dùng biết công việc được bàn giao, kết quả tuyển dụng thay đổi hoặc hồ sơ cần xử lý. Người nhận được xác định theo vai trò và phân công trong từng nghiệp vụ ATS. Thông báo gắn với JD, phiên tuyển dụng hoặc CV để hỗ trợ điều hướng đến công việc liên quan.

## 2. Nội dung đã thực hiện

| Hạng mục | Kết quả |
| --- | --- |
| Lưu thông báo | Bảng `notifications` lưu người nhận, người thao tác, sự kiện, nội dung, tài nguyên liên quan, thời gian tạo/đã đọc |
| API cá nhân | Danh sách có phân trang/bộ lọc, đếm chưa đọc, đọc một mục, đọc tất cả đến mốc thời gian |
| Tích hợp nghiệp vụ | Các điểm phát cho JD, phân công phiên, tiếp nhận CV, lỗi trích xuất, kết quả tuyển dụng, lịch phỏng vấn dạng text, lịch rảnh và lỗi email ứng viên |
| Realtime vừa bổ sung | WebSocket đẩy tín hiệu thông báo mới và thay đổi trạng thái đã đọc đến các kết nối của đúng user |
| Tính nhất quán | Ghi notification cùng transaction nghiệp vụ; chỉ phát realtime sau outer commit; xử lý rollback, savepoint và session tái sử dụng |
| Chống trùng | Unique `(event_id, recipient_id)`; chỉ phát realtime cho bản ghi vừa insert thành công |
| Bảo mật | Xác thực JWT qua frame đầu tiên, kiểm tra Origin và tài khoản; API không cho đọc/cập nhật thông báo của người khác |
| Quản lý kết nối | Nhiều tab, heartbeat, kiểm tra token hết hạn/tài khoản bị khóa, timeout socket chậm và dọn kết nối khi dừng |

Lưu DB, REST và các điểm phát nghiệp vụ đã có từ giai đoạn trước. Đợt cải tiến này bổ sung kênh realtime và hoàn thiện xử lý transaction/kết nối.

## 3. Luồng xử lý

```mermaid
sequenceDiagram
    participant B as Nghiệp vụ BE
    participant D as Database
    participant W as WebSocket BE
    participant C as Client
    B->>D: Cập nhật nghiệp vụ và lưu notification cùng transaction
    D-->>B: Commit thành công
    B->>W: Lên lịch notification.created
    W-->>C: Gửi tín hiệu tới đúng user
    C->>B: REST lấy danh sách và số chưa đọc
    B-->>C: Dữ liệu notification đã lưu
    C->>B: Đánh dấu đã đọc qua REST
    B->>D: Lưu read_at và commit
    B->>W: Lên lịch notification.read
    W-->>C: Đồng bộ các tab của user
```

Rollback không lưu/phát notification tương ứng. Nếu client mất kết nối, lịch sử vẫn còn trong DB để tải lại qua REST. Đã đọc thông báo không có nghĩa là hoàn thành công việc nghiệp vụ.

## 4. Người nhận theo role

| Vai trò | Thông báo liên quan |
| --- | --- |
| HR Manager | JD mới gửi; CV/OCR/email cần xử lý khi phiên chưa có HR |
| HR | Được giao/bỏ phân công phiên; CV mới, OCR cần kiểm tra, thay đổi lịch/kết quả và lỗi email của phiên phụ trách |
| Hiring Manager | Kết quả xử lý JD đã tạo; mở/đóng/đổi phân công phiên; kết quả tuyển dụng và lịch liên quan |
| Technical Interviewer | Có API notification cá nhân; chưa có sự kiện gửi phân công trực tiếp vì BE chưa có model phân công interviewer |
| Admin | Có API cá nhân; không tự động nhận bản sao mọi thông báo tuyển dụng |

Loại người thực hiện hành động khỏi danh sách nhận; bỏ tài khoản bị khóa/đã xóa; gộp người nhận trùng theo ID và role. Lịch rảnh interviewer đăng có thể phát thông báo cho HR/Hiring Manager của phiên; lịch rảnh không được xem là phân công phỏng vấn.

## 5. Công nghệ và thành phần

- **FastAPI WebSocket:** đẩy tín hiệu tới client đang kết nối.
- **JWT:** xác thực bằng access token hiện có, gửi trong frame đầu tiên thay vì URL.
- **SQLAlchemy AsyncSession:** lưu dữ liệu và xử lý tín hiệu sau commit/rollback.
- **Database:** model/publisher hỗ trợ PostgreSQL và SQLite; kiểm chứng đợt này dùng SQLite tạm.
- **Dishka:** đăng ký và cung cấp các phụ thuộc.
- **Asyncio:** gửi nền, timeout và quản lý nhiều kết nối. Chưa tích hợp Redis.

Thành phần chính: `src/modules/notifications/{api,publisher,realtime,service,events,models,dtos}.py`; `src/main.py` đăng ký module và dọn kết nối khi dừng. Realtime tái sử dụng bảng notification, không cần migration riêng.

## 6. Kết quả kiểm chứng local

Chạy Uvicorn loopback với HTTP/WebSocket thật, JWT thật, SQLite file tạm, DI/repository/service thật. Không sử dụng dữ liệu dự án hoặc gọi dịch vụ ngoài.

| Nhóm tình huống | Kết quả |
| --- | --- |
| Token sai/hết hạn, tài khoản khóa/xóa, Origin sai | Từ chối hoặc đóng kết nối theo quy định |
| Người nhận và hai tab | Đúng người nhận; hai tab nhận; user không liên quan không nhận |
| Commit/rollback/savepoint/session tái sử dụng | Chỉ phát sự kiện đã commit hợp lệ |
| Xử lý lặp cùng event | Không tạo/phát lại bản ghi trùng |
| REST đọc/đếm/read-all, phân quyền | Lưu trạng thái đúng; đọc thông báo người khác trả 404; cutoff tương lai trả 422 |
| Reconnect | Lấy lại lịch sử và trạng thái đã đọc qua REST |
| Token hết hạn, tài khoản bị khóa khi đang kết nối | Chặn gửi khi token hết hạn; đóng socket tài khoản bị khóa theo chu kỳ kiểm tra |
| Socket chậm và shutdown | Socket khỏe vẫn nhận; socket chậm bị ngắt; manager được dọn khi dừng |
| Ruff và diff | Đạt các kiểm tra đã chạy |

Kiểm chứng heartbeat dùng chu kỳ rút ngắn trong tiến trình kiểm tra. Kết quả xác nhận module notification và hợp đồng tích hợp local; chưa phải kiểm chứng xuyên suốt mọi nghiệp vụ ATS hoặc PostgreSQL.

## 7. Giới hạn và kế hoạch tiếp theo

Realtime hiện hoạt động trong một process BE. Khi chạy nhiều worker/instance hoặc tách worker nền, cần broker như Redis Pub/Sub. Tín hiệu socket có thể bị lỡ khi mất kết nối/quá tải; client cần đồng bộ lại qua REST.

Chưa bổ sung model phân công interviewer, nghiệp vụ offer/onboarding hoặc nhắc hạn SLA tự động. Vì vậy chưa tuyên bố hoàn tất thông báo cho mọi giai đoạn ATS. FE realtime chưa sửa trong đợt này.

Bước tiếp theo: nối FE với chuông thông báo, badge chưa đọc, danh sách, đánh dấu đã đọc, điều hướng và reconnect. Chi tiết giao thức: [notification-realtime.md](../notification-realtime.md). API và danh sách sự kiện: [README.md](README.md).
