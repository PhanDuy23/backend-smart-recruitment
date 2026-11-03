# JD-FLOW-001 — HM tạo JD và gửi HR Manager

## Luồng hiện hành

**HM soạn JD cơ bản → gửi HR Manager → HR Manager bổ sung thông tin tuyển dụng → hoàn thiện JD.**

Đây là quyết định thay thế luồng cũ HM → HR → HR Manager phê duyệt. HR chưa tham gia chức năng này; chưa triển khai phê duyệt hoặc đăng tuyển trong phạm vi hiện tại.

| Vai trò | Công việc |
| --- | --- |
| HM | Tạo JD nháp, xem danh sách/chi tiết JD của mình, sửa nội dung chuyên môn khi còn nháp, gửi HR Manager. |
| HR Manager | Bước kế tiếp: tiếp nhận và bổ sung địa chỉ, liên hệ, cách ứng tuyển; phần API này chưa triển khai. |
| HR | Chưa tham gia luồng tạo/hoàn thiện JD. |

## Phần đã triển khai ở BE

- HM tạo JD với `role` bắt buộc; có thể lưu nháp khi các nội dung còn lại chưa đầy đủ.
- Các trường HM được ghi: `role`, `level`, `skills`, `description`, `required_experience`, `min_experience_months`.
- Trước khi gửi, phải có vị trí, cấp bậc, kỹ năng, mô tả và yêu cầu kinh nghiệm không rỗng. Số tháng kinh nghiệm có thể để trống, nếu có phải không âm.
- Người tạo luôn lấy từ JWT/người dùng hiện tại; không nhận `created_by`, `status` hoặc các trường bổ sung của HR Manager trong body.
- Chỉ role HIRING_MANAGER được gọi 6 API; chỉ được truy cập JD do mình tạo. JD không tồn tại hoặc thuộc người khác cùng trả 404.
- HM chỉ được chỉnh khi DRAFT; gửi chuyển `DRAFT → PENDING_COMPLETION` và khóa chỉnh sửa.
- Gửi và ghi sự kiện SUBMITTED vào `jd_approval_events` trong cùng transaction, có khóa bản ghi. Gửi lại khi đã PENDING_COMPLETION trả JD hiện tại, không tạo thêm lịch sử.
- Không tạo phiên tuyển dụng, phân công HR, duyệt hoặc đăng tin khi submit.

## Trạng thái và tương thích

- Luồng API mới: `DRAFT → PENDING_COMPLETION` (chờ HR Manager bổ sung).
- Các trạng thái cũ PENDING_HR/PENDING/APPROVED/REJECTED/REQUESTED_CHANGES còn được giữ ở DB để không phá dữ liệu/chức năng hiện có; không được sinh bởi các thao tác tạo/sửa/gửi HM mới.
- Schema đã hỗ trợ COMPLETED; API HR Manager lưu thông tin bổ sung/xác nhận hoàn thiện sẽ triển khai sau.

## Tài liệu

- [API HM đã triển khai](api.md).
- [Schema và lịch sử migration](database.md).
- Model/DTO/service/router: `src/modules/jobs/`.
- Tài liệu FE cũ cần được đối chiếu với luồng mới này trước khi nối giao diện. Lần triển khai hiện tại không thay đổi FE.

### Xóa nháp

HM có thể xóa JD của mình ở DRAFT, nếu chưa có lịch sử hoặc phiên tuyển dụng tham chiếu. JD đã gửi không được xóa. Không thêm bảng/cột hoặc thay đổi schema trong lần bổ sung chức năng này.


## Hiện trạng luồng HM cơ bản

Đã triển khai 6 API: tạo nháp, danh sách có tìm/lọc/phân trang, chi tiết, sửa nháp, xóa nháp và gửi HR Manager. Luồng `DRAFT → PENDING_COMPLETION` đã nối FE. Xem trước tài liệu là chức năng FE; chưa có xuất PDF. Bước tiếp theo là HR Manager nhận/bổ sung/xác nhận hoàn thiện JD; chưa có API cho bước này.


## Chuẩn bị luồng HR Manager bổ sung

HR Manager sẽ xem danh sách JD HM đã gửi, xem nội dung chuyên môn, bổ sung benefits/employment_type/work_mode/work_location/contact_email/contact_phone/application_instructions, lưu tạm ở PENDING_COMPLETION, rồi xác nhận COMPLETED. Không sửa nội dung chuyên môn HM. Lưu bổ sung ghi RECRUITMENT_INFO_UPDATED; hoàn thiện ghi COMPLETED trong jd_approval_events. Chưa gồm phân công HR, phê duyệt hoặc đăng tuyển. Các thay đổi DB đã áp dụng; endpoint HR Manager chưa code. Chi tiết trường/ràng buộc xem [database.md](database.md).


## Cập nhật hiện trạng HR Manager — BE đã triển khai

5 API HR Manager hiện đã triển khai, xem [hr-manager-api.md](hr-manager-api.md). Các ghi chú trước đây về API HR Manager chưa triển khai là hiện trạng tại thời điểm chuẩn bị schema.

HR Manager xem JD đã gửi, lưu 7 trường bổ sung theo whitelist, xem lịch sử và xác nhận COMPLETED; không sửa chuyên môn HM. Lưu từng phần giữ PENDING_COMPLETION, không ghi audit nếu giá trị không đổi. Khi hoàn thiện cần quyền lợi, loại/hình thức công việc, email, hướng dẫn ứng tuyển; địa điểm bắt buộc với onsite/hybrid, số điện thoại tùy chọn. Sau COMPLETED khóa sửa, yêu cầu hoàn thiện lặp không thêm lịch sử. Chưa đăng tin/tạo phiên/phân công HR; FE HR Manager chưa tích hợp.

## FE đã tích hợp

### Liên kết JD và phiên tuyển dụng

JD chứa nội dung công việc; phiên là từng đợt tuyển sử dụng JD. Một JD có thể có nhiều phiên theo thời gian, nhưng API chỉ cho phép một phiên OPEN tại một thời điểm. Tạo phiên khóa bản ghi JD và kiểm tra OPEN trong cùng transaction để chặn hai request tạo đồng thời. Phiên hết hạn vẫn OPEN cho tới khi được đóng.

FE HR Manager đã có cột mã/trạng thái phiên, HR phụ trách và tab lịch sử phiên trong chi tiết JD. Mở thành công hiển thị ngay phiên vừa tạo; link hồ sơ chuyển trực tiếp vào phiên đó. Các phiên/CV lịch sử giữ nguyên. Không thêm hoặc sửa bảng/cột DB cho lần tích hợp này. Xem [hướng dẫn FE](../../../frontend-smart-recruitment/docs/jd/sessions.md).

Mục Yêu cầu & JD có giao diện riêng cho HR Manager để nhận JD, lưu bổ sung, hoàn thiện, mở phiên và xem lịch sử. HM xem được bản đầy đủ; chức năng xuất PDF đã có. Các ghi chú “chưa triển khai” ở những mục trước là mốc triển khai cũ. Xem [tài liệu FE](../../../frontend-smart-recruitment/docs/jd/hr-manager.md) và [luồng JD–phiên hiện tại](../../../frontend-smart-recruitment/docs/jd/sessions.md). Mở phiên trong ATS chưa có nghĩa là tự đăng tin lên các website tuyển dụng bên ngoài.


## JD gốc và bản đăng tuyển theo phiên — 03/11/2026

JD giữ email liên hệ và yêu cầu hồ sơ; HR Manager mở phiên với HR phụ trách, BE tự sinh email nhận CV riêng. HR sao chép thông tin và xuất PDF từ phiên để đăng tuyển. PDF chèn địa chỉ nhận CV, hạn nộp, mailto ứng tuyển; không ghi đè JD gốc. CV nhận đúng email phiên đi thẳng vào hàng chờ của HR phụ trách. Xem [nghiệp vụ và API](../recruitment-sessions/application-email.md).
