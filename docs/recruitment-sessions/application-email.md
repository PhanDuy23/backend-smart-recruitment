# Email nhận CV theo phiên

Cập nhật 03/11/2026. Chức năng đã triển khai FE và BE.

## Nghiệp vụ

Một JD dùng cho nhiều đợt tuyển, tối đa một phiên OPEN tại một thời điểm theo quy tắc hiện có. JD gốc giữ `contact_email` (email liên hệ giải đáp) và `application_instructions` (yêu cầu hồ sơ). Không sửa JD mỗi khi mở đợt mới.

Khi HR Manager mở phiên, bắt buộc chọn HR đang hoạt động. BE sinh mã `cv-<12 ký tự hex>` rồi tạo `<Gmail chung>+<mã>@gmail.com`. Không tạo tài khoản Google mới hoặc gọi API tạo alias. Gmail chung phải được cấu hình hợp lệ trong `GMAIL__MAILBOX`/cấu hình Gmail hiện có; hỗ trợ gmail.com/googlemail.com, kiểm tra giới hạn phần trước @. Chưa cần Gmail OAuth hoạt động để mở phiên, nhưng nhận thư thực tế cần kết nối hợp lệ.

Email được lưu cố định trong phiên, không tính lại theo HR hoặc email liên hệ JD. Không cho thay mã/email qua PATCH. Đổi HR chỉ đổi người phụ trách. Đóng phiên không tái sử dụng email hoặc mã cho đợt mới. Mã và email có unique constraint/index ở DB.

Giữ hộp Gmail hệ thống ổn định trong vận hành. Đổi hộp thư gốc không thể tự chuyển thư gửi đến địa chỉ đã đăng; cần kế hoạch chuyển đổi hộp thư và bài đăng, không ghi đè email lịch sử.

## Nhận thư

Luồng Gmail có sẵn tiếp tục đọc To/Cc/Delivered-To/X-Original-To và đối chiếu mã phiên. Nhận đúng alias, phiên OPEN còn hạn, JD COMPLETED/APPROVED, HR hợp lệ → lưu S3 và `PENDING_REVIEW` cho HR đó. Có mã tiêu đề `[mã]` là cách dự phòng; địa chỉ và tiêu đề mâu thuẫn hoặc nhiều mã → chờ điều phối. Thiếu/sai mã, phiên đóng/hết hạn → `UNCLASSIFIED`; thiếu HR hợp lệ → `UNASSIGNED`.

Không dùng semantic để quyết định đích nhận. Không tự extract trong bước nhận. Chống nhập trùng và lịch quét tự động giữ nguyên.

## API

- POST `/api/v1/recruitment-sessions`: BE luôn tự sinh `intake_code` (`cv-` + hex); giá trị `intake_code` client gửi (nếu có) bị bỏ qua. Thiếu HR trả 422. Gmail cấu hình sai trả 409.
- GET danh sách, GET chi tiết, POST tạo/đóng và PATCH phiên trả thêm `application_email: string | null` (chỉ đọc).
- PATCH phiên: thay đổi/xóa mã đã phát hành trả 409; không nhận trường `application_email` từ client.
- GET `/api/v1/recruitment-sessions/{id}/jd/pdf`: kiểm tra quyền xem phiên (HR được phân công, HM liên quan, HR Manager); phiên phải OPEN và chưa quá hạn, có email, JD sẵn sàng. PDF dùng nội dung JD đã lưu, bổ sung email nhận CV, email liên hệ, hạn nộp theo giờ Việt Nam, mã phiên và mailto có tiêu đề. Header `Cache-Control: no-store`.
- Xuất JD gốc hiện có vẫn hoạt động, không phải bản đăng của một phiên.

## DB và áp dụng

Thêm duy nhất `recruitment_sessions.application_email VARCHAR(255) NULL UNIQUE`; không thêm bảng. NULL để tương thích dữ liệu cũ chưa được bổ sung địa chỉ. Các mã `intake_code` cũ được giữ nguyên.

Migration `ce12ad34bf56` sau `bda1c203ef60` thêm schema. Với DB nằm đúng chuỗi migration, dùng Alembic upgrade rồi chạy script bổ sung dữ liệu. DB dev đang có revision legacy dùng:

```powershell
.\.venv\Scripts\python.exe scripts/apply_session_application_email.py
```

Script chạy transaction, thêm cột/index nếu thiếu, chỉ cập nhật các phiên chưa có email, dùng mã cũ (sinh mã từ UUID nếu thiếu). Chạy lại không ghi đè. Không sửa revision Alembic, không đổi JD/CV/trạng thái hoặc số lượng hồ sơ. DB dev đã áp dụng và bổ sung email cho 7 phiên. Migration downgrade bỏ cột email: không dùng khi đã phát hành bài đăng nếu chưa sao lưu.

## Kiểm thử

9 kiểm thử tạm BE đã qua: địa chỉ không hợp lệ/độ dài, tạo phiên với SQLite thật, routing alias, quyền HR khác phiên, email bất biến khi đổi HR, chặn đổi mã, đóng/mở lại cùng JD, địa chỉ khác nhau, không đưa thư của phiên đóng vào phiên mới, nội dung PDF và mailto, hạn nộp +07:00 và điều kiện chặn xuất. 5 test UI tạm xác nhận chỉ đọc, clipboard, mailto, preview/download cùng Blob, thu hồi URL, phiên đóng và thiếu email. File test tạm được xóa sau khi chạy theo yêu cầu. Test lifecycle hiện có cập nhật theo mã do BE sinh.

Kiểm thử không gửi email Google thật. Cần kết nối Gmail hợp lệ để kiểm tra nhập email thực tế.
