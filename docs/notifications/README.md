# Thông báo nội bộ — Backend

## Chức năng đã triển khai

Cập nhật ngày 01/12/2026: BE đã bổ sung WebSocket. Xem [tổng kết phục vụ báo cáo](implementation-report.md) và [giao thức realtime](../notification-realtime.md).

Thông báo được lưu trong PostgreSQL, theo từng tài khoản và có trạng thái chưa đọc/đã đọc. Tất cả năm role sử dụng chung API cá nhân; Admin không có quyền đọc hộ thông báo của người khác. Hệ thống chọn người nhận theo nghiệp vụ và phân công, không gửi mọi sự kiện cho mọi role.

| Sự kiện (`event_type`) | Người nhận |
| --- | --- |
| `JD_SUBMITTED` | Các HR Manager đang hoạt động |
| `JD_COMPLETED`, `JD_APPROVED`, `JD_REJECTED`, `JD_REQUESTED_CHANGES` | HM tạo JD |
| `SESSION_ASSIGNED` | HR được phân công mới |
| `SESSION_OPENED` | HM phụ trách phiên |
| `SESSION_UNASSIGNED` | HR cũ và HM khi thay đổi HR phụ trách |
| `SESSION_CLOSED` | HR và HM phụ trách phiên |
| `CV_RECEIVED` | HR phụ trách khi upload, đồng bộ Gmail hoặc điều phối hồ sơ vào phiên |
| `CV_EXTRACTION_REVIEW_REQUIRED`, `CV_EXTRACTION_FAILED` | HR phụ trách khi cần duyệt OCR hoặc xử lý lỗi trích xuất |
| `CV_STATUS_CHANGED` | HR/HM liên quan khi cập nhật kết quả vòng CV hoặc phỏng vấn |
| `CV_SCREENING_RESULT_CHANGED` | HM phụ trách khi HR thay đổi kết quả sàng lọc ở luồng email |
| `INTERVIEW_CREATED`, `INTERVIEW_UPDATED`, `INTERVIEW_CANCELLED` | HR/HM liên quan khi lịch dạng văn bản trên CV thay đổi |
| `AVAILABILITY_CREATED`, `AVAILABILITY_UPDATED`, `AVAILABILITY_DELETED` | HR/HM của phiên đang mở khi người dùng, gồm interviewer, thay đổi lịch rảnh gắn phiên |
| `CANDIDATE_EMAIL_FAILED`, `CANDIDATE_EMAIL_UNKNOWN` | HR phụ trách khi email ứng viên thất bại hoặc chưa xác định kết quả |

Không gửi cho người thực hiện, tài khoản bị khóa hoặc đã xóa mềm. CV/email cần xử lý nhưng phiên chưa có HR được phân công sẽ thông báo cho HR Manager. Gmail đồng bộ chạy tự động được xem là sự kiện hệ thống, không loại HR nhận thông báo chỉ vì họ khởi động tác vụ đồng bộ.

JD bị từ chối/yêu cầu sửa có `metadata.has_reason`; lý do chi tiết đọc từ API JD/lịch sử có kiểm tra quyền. Nội dung CV và email không được sao chép vào thông báo.

## API

Yêu cầu `Authorization: Bearer <access_token>`. Người nhận luôn lấy từ tài khoản xác thực.

| Phương thức | Endpoint | Chức năng |
| --- | --- | --- |
| GET | `/api/v1/notifications` | Danh sách cá nhân |
| GET | `/api/v1/notifications/unread-count` | Trả `data.count` |
| PATCH | `/api/v1/notifications/{id}/read` | Đánh dấu một thông báo đã đọc |
| POST | `/api/v1/notifications/read-all` | Đánh dấu đã đọc đến mốc `before` |
| WebSocket | `/api/v1/notifications/ws` | Nhận tín hiệu thông báo mới và thay đổi trạng thái đã đọc sau xác thực |

Query danh sách: `page` (mặc định 1), `page_size` (mặc định 20, tối đa 100), `is_read` (true/false, bỏ qua để lấy cả hai), `event_type` (lọc chính xác theo mã sự kiện).

Response danh sách:

```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "<uuid>",
        "actor_id": null,
        "event_type": "CV_RECEIVED",
        "title": "Có CV mới cần kiểm tra",
        "message": "Phiên cv-demo có hồ sơ mới cần kiểm tra.",
        "resource_type": "recruitment_session",
        "resource_id": "<uuid phiên>",
        "metadata": {
          "session_id": "<uuid phiên>",
          "cv_id": "<uuid CV>",
          "import_id": "<mã tiếp nhận>"
        },
        "created_at": "2026-11-20T03:00:00Z",
        "read_at": null
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20,
    "generated_at": "2026-11-20T03:01:00Z"
  }
}
```

`read-all` nhận body `{"before":"2026-11-20T03:01:00Z"}` và trả `data.updated_count`. Dùng `generated_at` từ lần lấy danh sách để giữ thông báo mới hơn mốc này ở trạng thái chưa đọc. `before` bắt buộc có múi giờ và không được nằm trong tương lai. Đánh dấu một thông báo trả bản ghi sau cập nhật; gọi lại giữ nguyên `read_at` đầu tiên.

Thông báo không tồn tại hoặc thuộc người khác đều trả 404. API không nhận người nhận do client chỉ định và không có endpoint tạo thông báo từ frontend. Mọi API xem tài nguyên đích vẫn kiểm tra quyền hiện tại, kể cả khi người dùng đã nhận thông báo trước khi đổi phân công.

## Cài đặt và luồng lưu

Chạy tại thư mục backend:

```powershell
uv run alembic upgrade head
uv run src/main.py
```

Migration `ab614fa3c102` tạo bảng `notifications`, unique `(event_id, recipient_id)`, index danh sách và partial index chưa đọc. Migration đồng thời nối hai head trước đó: `f19a72bce064` và `b29e4c71a063`; không sửa nội dung các migration cũ.

Luồng xử lý: kiểm tra nghiệp vụ → cập nhật dữ liệu → ghi thông báo trong cùng transaction → commit. Publisher không tự commit và không gọi dịch vụ ngoài. Với xử lý CV qua nhiều bước, thông báo được ghi cùng transaction cập nhật file/trạng thái cuối tương ứng; toàn bộ pipeline OCR/Gemini không phải một transaction duy nhất.

Sự kiện JD/phiên/lịch chỉ phát khi có chuyển trạng thái hoặc thay đổi dữ liệu thực tế. Nhận CV dùng mã sự kiện ổn định theo hồ sơ tiếp nhận và phiên. OCR dùng claim của lần xử lý khi có; lỗi email dùng mã email, lần thử và trạng thái. Unique constraint ngăn xử lý lại cùng sự kiện tạo thông báo trùng.

Các adapter nghiệp vụ nằm tại `src/modules/notifications/events.py`; publisher triển khai contract `NotificationPublisherABC` và nhận session của caller. API/query service được đăng ký bằng Dishka trong `notifications/di.py`. Các repository SQL của CV giữ việc cập nhật trạng thái/lịch và thông báo trong cùng transaction, gồm các luồng use case đang dùng chung repository.

## Phạm vi hiện tại

- Backend đã có WebSocket và REST; tích hợp chuông thông báo realtime trên FE là bước tiếp theo. Chưa có Web Push hoặc email thông báo nội bộ.
- Realtime hoạt động trong một process BE; nhiều worker/instance cần broker chuyển tiếp. Client đồng bộ dữ liệu qua REST sau reconnect hoặc khi bị lỡ tín hiệu.
- Lịch phỏng vấn hiện là text trên CV, chưa có bảng cuộc phỏng vấn và danh sách interviewer được phân công. Vì vậy chưa tự động gửi thông báo mời/đổi lịch cho interviewer. Lịch rảnh gắn phiên là thông tin khả dụng, không được xem là phân công phỏng vấn.
- Admin có API thông báo cá nhân; nghiệp vụ tuyển dụng hiện không tạo tác vụ xử lý cho Admin nên không tự sao gửi thông báo tuyển dụng cho role này.
- Thông báo đã đọc không hoàn thành công việc. Không tạo ngược thông báo cho dữ liệu lịch sử trước khi triển khai.
- Chưa triển khai nhắc hạn SLA định kỳ và offer/onboarding; cần bổ sung tại các luồng tương ứng khi triển khai nghiệp vụ.

## Kiểm thử

Ghi nhận lịch sử giai đoạn REST: tài liệu trước đây ghi 234 ca đã chạy trước khi xóa file kiểm thử bổ sung theo yêu cầu. Đây không phải số ca được chạy lại trong đợt realtime ngày 01/12/2026.

Đợt realtime đã kiểm chứng qua Uvicorn loopback, HTTP/WebSocket thật, JWT thật, SQLite file tạm và các thành phần Dishka DI/repository/service thật. Các nhóm kiểm tra đạt: người nhận, phân quyền, hai tab, commit/rollback/savepoint, chống trùng, REST đọc/đếm/read-all, reconnect, token hết hạn, tài khoản bị khóa, socket chậm và shutdown. Kiểm tra cũng chạy với middleware ứng dụng; giới hạn request được nâng trong tiến trình kiểm chứng để chạy liên tiếp các tình huống. Ruff và kiểm tra diff đạt.

Không dùng dữ liệu dự án hoặc dịch vụ ngoài. Chưa xác nhận PostgreSQL hay toàn bộ luồng màn hình ATS. Chi tiết: [notification-realtime.md](../notification-realtime.md).

Kế hoạch ban đầu: [implementation-plan.md](implementation-plan.md).
