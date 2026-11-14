# Đồng bộ Gmail tự động — EMAIL-AUTO-001

## Nghiệp vụ

Backend tự nhận file CV từ hộp thư tuyển dụng chung khi BE đang chạy, mặc định mỗi **24 giờ (86400 giây)**. Người dùng không cần mở FE hoặc nhấn nhận CV. Đây là polling định kỳ, không phải Gmail Push/Pub/Sub; thời gian nhận gồm chu kỳ chờ, thời gian xử lý và backlog.

Luồng: Gmail → kiểm tra file PDF/DOCX → lưu S3 → tạo hồ sơ nháp và bản ghi tiếp nhận → định tuyến vào phiên theo alias/mã tiêu đề → chờ duyệt. Không tự extract hoặc tự duyệt CV. Dùng lại `GmailCvSyncService.import_part`, cách chống trùng và quy tắc routing hiện có.

## Đồng bộ lần đầu và lấy thay đổi

1. Chỉ chạy khi có kết nối Gmail và HR Manager khởi tạo kết nối vẫn hoạt động, chưa bị xóa, còn đúng role.
2. Lấy `historyId` từ Gmail profile và lưu trước khi quét Inbox. Quét bù Inbox có attachment theo từng trang, mặc định 10 thư mỗi lượt; giữ page token qua restart.
3. Sau trang Inbox cuối, dùng mốc đã lưu để đọc các thay đổi xảy ra trong thời gian quét. Không lấy mốc mới sau khi quét vì có thể bỏ sót thư đến giữa quá trình.
4. Các lượt tiếp theo gọi `history.list` với mốc lưu, chỉ quan tâm messageAdded/labelAdded và INBOX. Gộp ID trùng; kiểm tra nhãn thực tế khi đọc thư, bỏ SENT/thư ngoài Inbox.
5. Lưu hàng đợi ID và page token trước khi nhập. Xử lý tối đa sync_batch_size thư mỗi lượt, kể cả một history record chứa nhiều thư. Chỉ chuyển trang/mốc sau khi nhập thành công toàn bộ batch tương ứng.
6. Khi không có thay đổi, không tải lại thư/file cũ. Tiến độ và thời điểm đồng bộ được lưu DB.

Tham chiếu: [Gmail synchronization](https://developers.google.com/workspace/gmail/api/guides/sync), [history.list](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list).

## Chống chạy trùng và phục hồi

- Một task theo lifespan của mỗi process phục vụ API; không chạy trong process giám sát reload. Shutdown hủy task trước khi đóng DI/DB.
- Lock asyncio trong process; PostgreSQL advisory transaction lock chung cho đồng bộ tự động và thủ công. Nhiều process dùng cùng DB chỉ một bên quét tại một thời điểm. Lock được giải phóng khi kết thúc/lỗi/mất kết nối.
- Attachment vẫn được khóa và chống nhập trùng theo mailbox/message/part như trước. S3 key cố định khi retry; crash không tạo thêm CV cho cùng attachment.
- Hết hạn history/page token (400/404): đặt lại tiến độ và đồng bộ bù Inbox, không xóa các CV đã nhập.
- Thư bị xóa trước khi đọc (404): bỏ qua. File sai định dạng/rỗng/quá lớn (400/413): bỏ qua và ghi log an toàn để không làm tắc cả luồng.
- Lỗi Gmail quota/quyền, mạng, S3: không bỏ qua checkpoint. Retry theo exponential backoff, cộng jitter nhỏ; trần hiệu lực là max(sync_max_backoff_seconds, sync_interval_seconds), không retry sớm hơn chu kỳ quét. Với mặc định quét ngày và trần 3600s, retry sau khoảng 24 giờ. Không tăng tốc khi backlog lớn.
- Sau khi kết nối Gmail thành công lại, bỏ thời gian backoff cũ để tiếp tục vào lượt gần nhất, vẫn giữ mốc đồng bộ nếu cùng mailbox.
- Nếu đổi mailbox, reset trạng thái cho mailbox mới. Nếu không có kết nối hoặc HR Manager không còn hợp lệ, không gọi Google.

## Cấu hình

FE HR Manager có nút **Quét mail mới** gọi API thủ công `/api/v1/email-cv/sync`, chọn 10/20/50 thư/lượt và quét trang tiếp khi có page token. Nút **Làm mới danh sách** chỉ tải lại bản ghi đã nhập; hai thao tác khác nhau. Quét thủ công không extract AI hay đổi chu kỳ tự động. CV được gắn phiên xem trong phiên hoặc bộ lọc chờ HR kiểm tra.

| Biến môi trường | Mặc định | Ý nghĩa |
| --- | --- | --- |
| GMAIL__AUTO_SYNC_ENABLED | true | Bật worker khi BE khởi động |
| GMAIL__SYNC_INTERVAL_SECONDS | 86400 | Mặc định 24 giờ; cho phép 60–86400s, chờ sau mỗi lượt xử lý |
| GMAIL__SYNC_BATCH_SIZE | 10 | Số thư mỗi lượt, từ 1 đến 20 |
| GMAIL__SYNC_MAX_BACKOFF_SECONDS | 3600 | Trần backoff cấu hình 60–86400s; trần hiệu lực không nhỏ hơn chu kỳ quét |

Cập nhật chu kỳ ngày: sửa `.env` và khởi động lại BE. Đây là chờ 24 giờ sau mỗi lượt, không phải lịch cố định lúc 00:00. Lượt đầu sau khởi động vẫn theo checkpoint/next_poll_at hiện có; không sửa dữ liệu DB hoặc tắt chức năng nhận thủ công. Worker gửi mail ứng viên không đổi chu kỳ.

Vẫn cần cấu hình Gmail OAuth, khóa mã hóa token và S3 như luồng thủ công. Không thêm quyền Google: vẫn Gmail readonly. Mặc định chỉ một hộp thư chung.

## Thay đổi DB

Thêm bảng **gmail_sync_states**, một bản ghi id=recruitment cho hộp thư hệ thống. Không sửa hoặc xóa bảng/CV cũ.

| Trường | Kiểu | Ý nghĩa |
| --- | --- | --- |
| id | varchar(20), PK | Khóa singleton recruitment |
| mailbox | varchar(255), NOT NULL | Mailbox tương ứng checkpoint |
| history_id | varchar(255), NULL | Mốc thay đổi đã xử lý xong; để string vì ID Google không nên ép int |
| bootstrap_history_id | varchar(255), NULL | Mốc chụp trước khi quét bù Inbox |
| bootstrap_page_token | text, NULL | Trang Inbox cần xử lý tiếp |
| history_page_token | text, NULL | Trang history cần xử lý tiếp |
| pending_batch | text, NULL | JSON nội bộ: các ID thư chưa nhập, next_page và history_id của trang đang xử lý |
| last_checked_at | timestamptz, NULL | Lần bắt đầu kiểm tra gần nhất |
| last_success_at | timestamptz, NULL | Lần hoàn thành một lượt gần nhất; không có nghĩa toàn bộ backlog đã hết |
| next_poll_at | timestamptz, NULL | Thời điểm sớm nhất có thể chạy tiếp, gồm backoff |
| last_error | text, NULL | Mô tả lỗi an toàn, không chứa token/nội dung mail |
| consecutive_failures | integer, NOT NULL, mặc định 0 | Đếm lỗi liên tiếp để tăng thời gian chờ |

Migration: `bda1c203ef60_gmail_sync_state`, nối sau `bc09ea68fd49`. DB theo chuỗi chuẩn chạy Alembic upgrade head. DB legacy của dự án dùng `python scripts/apply_gmail_sync_state_legacy.py` để tạo riêng bảng mới, kiểm tra schema và giữ nguyên version Alembic; script có thể chạy lại.

## API và FE

GET /api/v1/email-cv/connection vẫn chỉ HR Manager, thêm object auto_sync: enabled, interval_seconds, phase (disabled/waiting/initial_sync/incremental), last_checked_at, last_success_at, next_poll_at, last_error. Không trả history token hoặc pending batch.

Màn CV tiếp nhận hiển thị chế độ tự nhận, lần thành công và lỗi/thời điểm thử lại. FE cập nhật trạng thái mỗi 30s, cập nhật danh sách tiếp nhận mỗi 15s khi auto sync bật và Gmail kết nối. Các lượt đọc FE này đọc BE/DB, không phải quét Inbox. Nút nhận thủ công vẫn dùng được để nhập bù; trả 409 nếu có lượt đồng bộ khác đang giữ lock.

## Giới hạn

Polling và đọc mail mới vẫn tiêu tốn quota. Batch mặc định 10 giúp hạn chế tải, không phải cam kết không bao giờ chạm quota: một mail có thể chứa nhiều attachment và các ứng dụng khác có thể dùng cùng quota. BE phải chạy liên tục. Gmail lịch sử hết hạn có thể cần đọc lại Inbox. Không có Pub/Sub, tự extract, thông báo WebSocket hoặc phân quyền intake mới trong chức năng này.

## Kiểm chứng triển khai (03/11/2026)

- 11 ca worker mới trên SQLite/Gmail/S3 mô phỏng: bootstrap nhiều trang, restart, poll rỗng, batch giới hạn, history phân trang, backoff, checkpoint khi lỗi/hủy, history hết hạn, thư bị xóa, file hỏng, bật/tắt và khóa chạy trùng.
- Tổng 41 test BE (gồm 30 test JD/Gmail hiện có) và 19 test FE pass; TypeScript, lint FE và build FE pass. File test tạm đã được xóa theo quy ước dự án.
- Bảng gmail_sync_states đã áp dụng vào DB local bằng script legacy, giữ nguyên version Alembic và dữ liệu cũ. BE khởi động được, task worker đã chạy và ghi last_checked_at/next_poll_at.
- Kết nối Gmail local hiện requires_reconnect=true nên chưa xác nhận nhận CV thật sau lần triển khai này. HR Manager cần vào CV tiếp nhận → Kết nối lại Gmail; callback thành công bỏ backoff cũ, worker tiếp tục vào lượt gần nhất. Không ghi token/credentials vào tài liệu.
# Luồng tiếp nhận và điều phối

Xem [Phân tách tiếp nhận và xử lý CV](intake-workflow.md) để phân biệt trách nhiệm HR Manager, HR và CV Hub. Đồng bộ tự động giữ nguyên cơ chế nhận CV và lưu S3.

