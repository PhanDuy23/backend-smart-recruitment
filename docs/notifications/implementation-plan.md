# Kế hoạch triển khai Backend thông báo nội bộ

Trạng thái triển khai và API thực tế: [README.md](README.md).

> Đây là kế hoạch ban đầu của giai đoạn REST. Đến 01/12/2026, BE đã bổ sung WebSocket và kiểm chứng module notification ở local. Các đoạn bên dưới xem WebSocket là giai đoạn sau được giữ để thể hiện kế hoạch ban đầu. Trạng thái hiện tại xem [tổng kết triển khai](implementation-report.md) và [giao thức realtime](../notification-realtime.md).

## 1. Mục tiêu và phạm vi

Bổ sung thông báo trong hệ thống Smart Recruitment để người dùng biết khi có công việc được bàn giao, thay đổi kết quả xử lý hoặc hồ sơ cần chú ý. Thông báo gắn với đối tượng nghiệp vụ để frontend có thể mở đúng JD, phiên tuyển dụng hoặc CV.

Giai đoạn đầu triển khai lưu thông báo, danh sách cá nhân, số lượng chưa đọc và đánh dấu đã đọc. Frontend lấy dữ liệu qua REST API định kỳ. WebSocket, push notification, email nội bộ và nhắc hạn tự động được xem xét ở giai đoạn sau.

Thông báo đã đọc chỉ phản ánh người dùng đã xem; trạng thái hoàn thành công việc vẫn được quản lý tại JD, phiên tuyển dụng và CV.

## 2. Sự kiện và người nhận

| Sự kiện | Người nhận | Nội dung chính |
| --- | --- | --- |
| HM gửi JD | HR Manager đang hoạt động | Có JD mới cần xử lý |
| JD được duyệt, từ chối hoặc yêu cầu chỉnh sửa | HM tạo JD | Kết quả xử lý và lý do nếu có |
| Phiên tuyển dụng được tạo hoặc đổi HR phụ trách | HR được phân công mới | Thông tin phiên và công việc tiếp nhận |
| CV được tiếp nhận vào phiên | HR phụ trách phiên | Có hồ sơ mới cần kiểm tra |
| Trích xuất CV chuyển sang cần duyệt hoặc thất bại | HR phụ trách phiên | Cần kiểm tra nội dung hoặc xử lý lại |
| Lịch phỏng vấn được tạo, thay đổi hoặc hủy | HR và interviewer được phân công | Nội dung thay đổi lịch |

Thông báo lịch phỏng vấn chỉ được tích hợp khi luồng lưu lịch và phân công người tham gia đã xác định đầy đủ. Các sự kiện khác bám theo service và trạng thái hiện có; không phát thông báo khi chỉ lưu bản nháp hoặc thao tác không làm thay đổi dữ liệu.

Với sự kiện gửi JD, phạm vi hiện tại là doanh nghiệp dùng chung dữ liệu nên gửi cho các HR Manager đang hoạt động. Khi có phân công theo phòng ban, thu hẹp người nhận theo phạm vi phụ trách. Không gửi cho chính người thực hiện hoặc tài khoản ngừng hoạt động.

## 3. Thiết kế dữ liệu

Tạo bảng `notifications`; mỗi bản ghi tương ứng một người nhận của một sự kiện.

| Trường | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `id` | UUID, khóa chính | Mã thông báo |
| `recipient_id` | UUID, khóa ngoại users | Người nhận |
| `actor_id` | UUID, nullable, khóa ngoại users | Người thực hiện; null nếu do hệ thống |
| `event_id` | UUID | Mã của một lần phát sinh sự kiện |
| `event_type` | VARCHAR | Loại sự kiện, ví dụ `JD_SUBMITTED` |
| `title` | VARCHAR(255) | Tiêu đề ngắn |
| `message` | TEXT | Nội dung thông báo |
| `resource_type` | VARCHAR | Loại đối tượng: JD, phiên tuyển dụng, CV, lịch phỏng vấn |
| `resource_id` | UUID | Mã đối tượng liên quan |
| `metadata` | JSONB | Ngữ cảnh tối thiểu, ví dụ mã phiên hoặc trạng thái mới |
| `created_at` | TIMESTAMPTZ | Thời điểm tạo |
| `read_at` | TIMESTAMPTZ, nullable | Null nếu chưa đọc |

Đặt ràng buộc duy nhất `(event_id, recipient_id)` để chống tạo trùng khi xử lý lại cùng sự kiện. `event_id` phải được tạo và giữ ổn định theo lần chuyển trạng thái, không tạo mới cho mỗi lần retry. Lần chuyển trạng thái tiếp theo có mã sự kiện mới.

Tạo index `(recipient_id, created_at DESC, id DESC)` cho danh sách và partial index theo `recipient_id` với điều kiện `read_at IS NULL` cho đếm chưa đọc. `resource_id` là tham chiếu đa loại nên không đặt khóa ngoại trực tiếp; API nghiệp vụ kiểm tra lại đối tượng và quyền truy cập khi mở chi tiết.

## 4. API dự kiến

Tất cả endpoint yêu cầu xác thực và chỉ thao tác trên thông báo của tài khoản hiện tại.

| Phương thức | Endpoint | Chức năng |
| --- | --- | --- |
| GET | `/api/v1/notifications` | Danh sách, phân trang, lọc đã đọc/chưa đọc và loại sự kiện |
| GET | `/api/v1/notifications/unread-count` | Tổng số thông báo chưa đọc |
| PATCH | `/api/v1/notifications/{id}/read` | Đánh dấu một thông báo đã đọc |
| POST | `/api/v1/notifications/read-all` | Đánh dấu đã đọc đến mốc thời gian được chọn |

Danh sách sắp xếp mới nhất trước, dùng `id` để ổn định thứ tự khi trùng thời gian. Giới hạn `page_size` tối đa 100. Response sử dụng cấu trúc dữ liệu và phân trang thống nhất của dự án.

API đánh dấu đã đọc có tính idempotent: gọi lại không thay đổi thời điểm đã đọc trước đó. `read-all` nhận `before` để thông báo mới phát sinh sau mốc này vẫn chưa đọc. Thông báo không tồn tại hoặc thuộc người khác đều trả 404. Không mở API cho client tự tạo thông báo hoặc truyền tùy ý người nhận.

## 5. Kiến trúc và cách tích hợp

Tạo module `src/modules/notifications/` gồm model, repository, service, DTO, API và Dishka provider. Khai báo interface phát thông báo dùng chung tại `shared/application/interfaces/notification_publisher.py`; các module nghiệp vụ phụ thuộc interface thay vì import implementation của nhau.

Luồng xử lý:

```text
Thao tác nghiệp vụ hợp lệ
    → cập nhật trạng thái nghiệp vụ
    → xác định sự kiện và người nhận
    → ghi thông báo trong cùng transaction
    → commit
    → frontend lấy danh sách và số lượng chưa đọc qua API
```

Service phát thông báo sử dụng `AsyncSession` của thao tác nghiệp vụ, chỉ ghi/flush và không tự commit. Transaction rollback phải đồng thời hủy thay đổi nghiệp vụ và thông báo. Những service hiện tự mở hoặc commit session cần được điều chỉnh tại điểm tích hợp để bảo đảm nguyên tắc này. Không dùng `BackgroundTasks` để ghi thông báo sau commit vì có thể mất thông báo khi tiến trình dừng.

Các điểm tích hợp chính:

- `jobs/service.py`: sự kiện HM gửi JD.
- `jobs/hr_manager_service.py`: kết quả duyệt, từ chối và yêu cầu chỉnh sửa JD.
- `jobs/sessions_service.py`: tạo phiên, đổi HR phụ trách và tiếp nhận CV theo phiên.
- `email_cv`: phát thông báo tại thời điểm CV được lưu và gắn phiên thành công; tránh phát lặp khi Gmail đồng bộ lại hoặc cùng hồ sơ đi qua nhiều bước tiếp nhận.
- `cv/application`: phát thông báo khi trạng thái trích xuất được lưu thành `review_required` hoặc thất bại cuối cùng; không thông báo mỗi lần worker thử lại.

Mỗi sự kiện có một điểm phát chính để tránh trùng giữa upload, đồng bộ Gmail và xử lý CV. Lưu thông báo sau khi có đối tượng đích đủ để người nhận xem hoặc xử lý. Việc xác định người nhận dựa trên phân công được lưu tại thời điểm sự kiện.

## 6. Quy tắc bảo mật và vận hành

- Lấy `recipient_id` từ tài khoản xác thực khi đọc/cập nhật; không cho Admin mặc định đọc thông báo riêng của người khác.
- Quyền xem thông báo không thay thế quyền xem tài nguyên. Nếu HR đã bị đổi phân công hoặc tài nguyên bị xóa, endpoint chi tiết vẫn kiểm tra quyền và trạng thái hiện tại.
- Chỉ lưu thông tin ngắn phục vụ điều hướng; không đưa toàn bộ CV, token, đường dẫn S3 ký sẵn hoặc dữ liệu nhạy cảm vào nội dung/metadata.
- Lưu thời gian theo UTC; frontend hiển thị theo múi giờ người dùng.
- Ghi log loại sự kiện, mã đối tượng và số người nhận để truy vết; không ghi nội dung CV vào log.

## 7. Các bước triển khai và nghiệm thu

1. Tạo migration Alembic, model, index và repository cho bảng thông báo.
2. Xây dựng service phát thông báo, interface dùng chung và đăng ký DI.
3. Triển khai bốn API cá nhân và đăng ký router tại `src/main.py`.
4. Tích hợp lần lượt luồng JD, phân công phiên, nhận CV và trạng thái trích xuất. Tích hợp lịch phỏng vấn khi có đủ dữ liệu phân công.
5. Kiểm thử phân quyền, rollback đồng thời, chống trùng khi retry, đếm chưa đọc và đánh dấu đã đọc.

Tiêu chí nghiệm thu: đúng người nhận, đúng tài nguyên, chỉ phát khi nghiệp vụ thành công; retry không tạo bản ghi trùng; không đọc/cập nhật được thông báo của người khác; thông báo đã đọc không làm thay đổi trạng thái công việc. Kiểm thử `read-all` phải bảo đảm thông báo mới hơn mốc `before` vẫn chưa đọc.

Kế hoạch này chỉ bổ sung backend thông báo nội bộ. Frontend có thể sử dụng API để xây dựng biểu tượng chuông, số lượng chưa đọc và danh sách thông báo ở bước tiếp theo.
