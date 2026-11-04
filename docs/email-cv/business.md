# Nghiệp vụ tiếp nhận CV qua email

## 1. Hộp thư tuyển dụng chung

Doanh nghiệp tạo một tài khoản Gmail riêng để nhận CV, ví dụ `tuyendung.congty@gmail.com`. HR Manager kết nối hộp thư này với ATS và cấp quyền để hệ thống đọc thư, lấy file CV.

Gmail tuyển dụng độc lập với tài khoản Admin/HR đăng nhập ATS; không phải tài khoản được tạo qua API `/users/`. Các HR xử lý hồ sơ trên website mà không cần dùng chung mật khẩu Gmail.

Ứng viên không cần tài khoản ATS, chỉ gửi email kèm CV tới địa chỉ tuyển dụng được công bố.

## 2. Xác định vị trí và JD ứng tuyển

Mỗi vị trí tuyển dụng có một mã riêng và JD tương ứng. Tin tuyển dụng công bố địa chỉ nhận CV và yêu cầu ứng viên ghi đúng mã trong tiêu đề email.

Ví dụ:

| Mã tuyển dụng | Vị trí | JD tương ứng |
| --- | --- | --- |
| `BE-001` | Backend Developer | JD Backend |
| `FE-001` | Frontend Developer | JD Frontend |

Ứng viên ứng tuyển Backend gửi email theo hướng dẫn:

```text
Đến: tuyendung.congty@gmail.com
Tiêu đề: [BE-001] Nguyễn Văn An
Đính kèm: CV.pdf
```

Hệ thống đọc mã `BE-001` để xác định vị trí và JD tương ứng, không xác định ý định ứng tuyển chỉ dựa vào nội dung CV.

## 3. Luồng xử lý tổng quan

1. Ứng viên gửi email kèm CV tới Gmail tuyển dụng chung.
2. ATS tiếp nhận thư và lấy file CV từ hộp thư đã kết nối.
3. Hệ thống đọc mã tuyển dụng trong tiêu đề để xác định vị trí.
4. Lưu thông tin ứng viên, CV và tạo hồ sơ ứng tuyển gắn với vị trí đó; AI hỗ trợ trích xuất thông tin CV.
5. HR xem hồ sơ trên website, kiểm tra thông tin và tiếp tục sàng lọc theo JD.

Nếu thiếu mã, mã không hợp lệ hoặc có nhiều mã gây mơ hồ, hồ sơ được đưa vào **Chờ phân loại** để HR kiểm tra và gán vị trí. Hồ sơ không bị bỏ mất vì sai tiêu đề. AI có thể hỗ trợ gợi ý, không tự quyết định vị trí ứng tuyển thay ứng viên/HR.

## 4. Nguyên tắc quản lý hồ sơ

- Một hộp thư chung nhận CV cho nhiều vị trí; phân loại bằng mã tuyển dụng.
- Một ứng viên có thể ứng tuyển nhiều vị trí. Mỗi vị trí có hồ sơ ứng tuyển và kết quả đánh giá riêng; CV không bị gắn cố định với một JD duy nhất.
- Lưu nguồn tiếp nhận là email và định danh thư/file để tránh nhập trùng khi đồng bộ lại.
- CV xuất hiện trên website sau khi được tiếp nhận và xử lý, không mặc định xuất hiện ngay khi email đến.

Tài liệu này ghi nhận nghiệp vụ mục tiêu đã thống nhất, chưa phải chức năng đã triển khai hoặc thiết kế kỹ thuật/API.

## 5. Chi phí và hạn mức Gmail API

Thông tin đối chiếu tài liệu Google ngày **23/10/2026**; chính sách có thể thay đổi, cần kiểm tra lại các link bên dưới trước khi triển khai thực tế.

Gmail API tính mức sử dụng bằng **quota units**, không tính token AI như Gemini/ChatGPT. Mỗi thao tác đọc thư hoặc lấy file đính kèm tiêu thụ một lượng quota; không thể hiểu một quota unit là một email hoặc một CV.

Theo tài liệu hiện tại, các hạn mức áp dụng cho project mới gồm:

| Loại hạn mức | Giá trị |
| --- | --- |
| Theo phút cho mỗi project | 1.200.000 quota units/phút |
| Theo phút cho mỗi người dùng trong project | 6.000 quota units/phút |
| Ngưỡng sử dụng tiêu chuẩn theo ngày cho mỗi project | 80.000.000 quota units/ngày; dưới ngưỡng không phát sinh phí Gmail API |

Ví dụ mức tiêu thụ: `messages.list` là 5 units, `messages.get` là 20 units (60 khi lấy định dạng full/raw/html), `messages.attachments.get` là 20 units. Cần tính cả việc kiểm tra thư, đọc nội dung và tải file; đồng bộ lại nhiều lần vẫn có thể tiêu thụ quota.

Gmail API không miễn phí vô hạn. Google công bố kế hoạch tính phí khi vượt ngưỡng sử dụng tiêu chuẩn và yêu cầu billing cho việc tăng quota, với thông báo trước ít nhất 90 ngày. Tài liệu được kiểm tra vẫn nêu sẽ cung cấp thêm chi tiết thanh toán trong năm 2026; không coi ngưỡng trên là bảng giá vượt mức đã có hiệu lực. Khi đạt giới hạn tốc độ, backend cần chờ và thử lại phù hợp.

| Công việc | Quota/chi phí liên quan |
| --- | --- |
| Đọc Gmail, tải CV | Quota Gmail API; trong hạn mức tiêu chuẩn không phát sinh phí API theo tài liệu hiện tại. |
| AI trích xuất nội dung CV | Hạn mức/phí của Gemini hoặc dịch vụ AI đang sử dụng, tính riêng. |
| Chạy backend, lưu CV và database | Chi phí hạ tầng tương ứng, tính riêng. |

Việc bật Gmail API không tự đồng nghĩa bị trừ token AI hoặc credit. Với bản thử nghiệm nhận CV, có thể bắt đầu trong hạn mức tiêu chuẩn và theo dõi quota trong Google Cloud Console; không mặc định dịch vụ khác như lưu trữ, máy chủ hoặc xử lý AI cũng miễn phí.

Nguồn chính thức để đọc lại:

- [Gmail API — Usage limits](https://developers.google.com/workspace/gmail/api/reference/quota): hạn mức theo phút, ngưỡng theo ngày và quota từng phương thức.
- [Google Workspace standardized model for agent tools and APIs](https://developers.google.com/workspace/tools-safety): thay đổi quota, kế hoạch billing và thời gian thông báo.
- [Gmail API — Resolve errors](https://developers.google.com/workspace/gmail/api/guides/handle-errors): xử lý lỗi hạn mức và thử lại.


## Bổ sung tự động nhận CV

Hệ thống tự lấy thay đổi Gmail khi BE chạy, không cần bấm nhận CV. Lần đầu đồng bộ bù Inbox rồi chuyển sang history.list. Không tự extract/duyệt. Chi tiết tại [auto-sync.md](auto-sync.md).


## Thông báo đạt vòng CV — 03/11/2026

BE đã tách kết quả sàng lọc PASSED/REJECTED khỏi trạng thái tiếp nhận ACCEPTED. Chỉ HR phụ trách phiên OPEN xác nhận kết quả và yêu cầu gửi; kết quả PASSED không tự gửi mail. Gmail chung gửi từ hàng chờ, HR xem trước/chỉnh nội dung và xác nhận người nhận; lưu lịch sử và lỗi. HR Manager chỉ xem theo dõi. Thêm 4 cột screening vào gmail_cv_imports và một bảng candidate_emails; không thêm bảng applications. Chưa triển khai đặt lịch phỏng vấn hoặc đọc phản hồi. Xem [API, schema và cách kiểm thử](candidate-emails.md).
