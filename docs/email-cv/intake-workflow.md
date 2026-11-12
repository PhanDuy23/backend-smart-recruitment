# Phân tách tiếp nhận và xử lý CV

Cập nhật: 06/11/2026.

## Trách nhiệm

- HR Manager: điều phối CV thiếu mã phiên hoặc phiên chưa có HR hợp lệ; xem file gốc, chọn phiên đang mở có HR đang hoạt động, hoặc loại file kèm lý do. Không tiếp nhận nội dung CV thay HR.
- HR: kiểm tra file gốc và tiếp nhận/từ chối CV trong phiên được phân công. Chỉ xử lý khi phiên đang mở. Tiếp nhận CV không có nghĩa là tuyển ứng viên.
- CV Hub (`POST /api/v1/cvs/filter`): danh sách CV theo **phiên** — **không** ẩn CV chỉ vì `gmail_cv_imports.intake_status` chưa `ACCEPTED`. Trạng thái intake Gmail dùng trên màn **CV tiếp nhận** (`/email-cv/intake`), không dùng để loại khỏi filter mặc định.

## Luồng

Gmail → lưu S3 → nhận diện phiên. Đúng phiên và có HR hợp lệ → `PENDING_REVIEW` trực tiếp trong phiên. Thiếu phiên → `UNCLASSIFIED`; thiếu HR hợp lệ → `UNASSIGNED`. HR Manager gán phiên thành công chuyển sang `PENDING_REVIEW`, không cần thêm bước duyệt của Manager. HR quyết định → `ACCEPTED` hoặc `INVALID`.

Các thao tác ghi lịch sử. CV đã chuyển vào phiên không được gán lại hoặc duyệt qua API tiếp nhận; quyết định cuối không được đảo ngược. Gửi lại cùng quyết định không tạo thêm sự kiện. Luồng này không tự chạy trích xuất AI.

## API

- `GET /api/v1/email-cv/intake?view=needs_attention|routed|discarded`: mặc định `needs_attention`; nhóm lần lượt gồm `UNCLASSIFIED/UNASSIGNED`, `PENDING_REVIEW/ACCEPTED`, `INVALID`. Phân trang, tìm kiếm, lọc trạng thái áp dụng trong nhóm.
- `POST /api/v1/email-cv/intake/{id}/decision`: HR Manager, chỉ `assign` hoặc `reject`. Loại file bắt buộc lý do; gán phiên bắt buộc HR hợp lệ.
- `GET /api/v1/recruitment-sessions/{id}/cvs/{import_id}/file`: xem file S3, kiểm tra quyền xem phiên và CV thuộc đúng phiên, phản hồi không cache.
- API quyết định CV trong phiên: chỉ HR đang phụ trách phiên mở. Khóa bản ghi phiên/CV khi ghi; chỉ nhận hồ sơ đã chuyển tới HR.

## Database

Không thêm bảng, trường hoặc migration. Dùng lại `gmail_cv_imports`, sự kiện tiếp nhận, liên kết phiên và HR hiện có. Dữ liệu cũ giữ nguyên; các CV đã có trạng thái cuối không bị đổi trạng thái tự động.

## Kiểm thử

Kiểm tra nhóm mặc định, chuyển CV sang lịch sử, chặn Manager duyệt sau chuyển, phiên đóng, thiếu HR, lý do loại file, quyền quyết định trong phiên và đọc file đúng phiên. Không thay dữ liệu CV chưa trích xuất bằng học vấn, kinh nghiệm hoặc nhận xét giả định.
