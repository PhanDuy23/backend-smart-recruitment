# Ghi chú setup Gmail nhận CV

Ghi nhận ngày **23/10/2026**. Tên mục trên Google Cloud có thể thay đổi theo giao diện.

## 1. Mục tiêu và tài khoản sử dụng

Hộp thư tuyển dụng chung: `hoanghaothien000@gmail.com`.

Ứng viên gửi email kèm CV tới Gmail này. ATS đọc hộp thư, lấy file CV và phân vào phiên theo mã/email phụ. Gmail chung cũng được dùng gửi thông báo đạt vòng CV do HR phụ trách xác nhận; xem [đặc tả gửi email ứng viên](candidate-emails.md). Không cần chuyển tiếp thư sang tài khoản cá nhân của HR.

Đây là tài khoản Gmail thật, độc lập với tài khoản Admin/HR trong ATS. API `/users/` không tạo tài khoản Gmail. Đăng nhập Google Cloud bằng tài khoản này không tự cấp quyền cho backend đọc Gmail.

## 2. Tạo project và bật Gmail API

1. Mở [Google Cloud Console](https://console.cloud.google.com/).
2. Chọn **Create or select a project → New Project**, đặt tên, ví dụ `Smart Recruitment`, rồi chọn project vừa tạo.
3. Vào **APIs & Services → Library**, tìm **Gmail API** có biểu tượng Gmail và mô tả đọc/quản lý dữ liệu hộp thư.
4. Nhấn **Enable**. API dùng cho luồng hiện tại là Gmail API REST.

Thông tin quota/chi phí đã ghi tại [nghiệp vụ nhận CV, mục 5](business.md#5-chi-phí-và-hạn-mức-gmail-api). Bật API không đồng nghĩa ATS đã kết nối hộp thư.

## 3. Cấu hình màn hình cấp quyền OAuth

Vào **APIs & Services → OAuth consent screen**, hoặc mở [Google Auth Platform](https://console.cloud.google.com/auth/overview). Chọn đúng project.

Nếu chưa cấu hình, nhấn **Get started** và hoàn thành:

| Mục | Giá trị / Cách điền |
| --- | --- |
| App Information → App name | `Smart Recruitment` |
| User support email | Chọn email hỗ trợ của mình. |
| Audience | `External` cho Gmail cá nhân. |
| Contact Information | Email liên hệ của mình. |
| Finish | Xác nhận điều khoản nếu có, rồi **Create**. |

### Test users

Vào **Audience → Test users → Add users**, thêm `hoanghaothien000@gmail.com` và lưu. Giữ chế độ **Testing** trong giai đoạn phát triển.

Test users là tài khoản Google được phép thử cấp quyền cho ứng dụng khi đang Testing. Cần thêm chính Gmail nhận CV dù đây cũng là tài khoản dùng quản lý project. Không thêm ứng viên hoặc tài khoản HR của ATS vào danh sách này chỉ vì họ dùng hệ thống. Ứng viên vẫn gửi email bình thường, không cần được liệt kê.

### Quyền đọc hộp thư

Vào **Data Access → Add or remove scopes**, tìm `gmail.readonly` hoặc thêm thủ công:

```text
https://www.googleapis.com/auth/gmail.readonly
https://www.googleapis.com/auth/gmail.send
```

Nhấn **Update**, rồi **Save** nếu giao diện yêu cầu. Cấp cả quyền đọc email/lấy file đính kèm và gửi thông báo ứng viên. Không xin quyền sửa/xóa thư. Kết nối cũ chỉ có `gmail.readonly` cần HR Manager gọi lại luồng `/api/v1/email-cv/oauth/start`, mở URL trả về trong cùng trình duyệt và đồng ý cả hai quyền. Việc mở rộng scope không tự cấp quyền cho token cũ. Chưa cấp quyền gửi thì nhận CV vẫn dùng được; thư gửi bị từ chối sẽ ghi FAILED và cần HR thử lại sau khi kết nối lại.

## 4. Tạo OAuth Client

Vào **Clients → Create client**:

| Trường | Cấu hình |
| --- | --- |
| Application type | `Web application` |
| Name | `Smart Recruitment Backend` |
| Authorized JavaScript origins | Để trống cho luồng OAuth xử lý tại backend đang dự kiến. |
| Authorized redirect URIs | `http://localhost:8000/api/v1/email-cv/oauth/callback` |
| Use this client for an AI-powered agent | Không tick với luồng gọi Gmail REST API trực tiếp hiện tại. |

Nhấn **Create**, tải **Download JSON** và lưu Client ID/Client Secret trước khi đóng hộp thoại. Không commit JSON hoặc secret thật lên Git và không đưa vào tài liệu/chat. Nếu secret đã bị chia sẻ, tạo secret mới và vô hiệu hóa secret cũ.

Checkbox AI-powered agent dùng để khai báo client đại diện cho AI agent, chẳng hạn agent dùng Google Workspace MCP. AI trích xuất nội dung CV sau khi backend tải file về không tự biến kết nối Gmail này thành AI agent. Xem [Manage OAuth Clients](https://support.google.com/cloud/answer/15549257).

## 5. Cấu hình trong backend

Điền giá trị thật vào `.env` ở máy chạy backend:

```dotenv
GMAIL__CLIENT_ID=<client-id>
GMAIL__CLIENT_SECRET=<client-secret>
GMAIL__REDIRECT_URI=http://localhost:8000/api/v1/email-cv/oauth/callback
GMAIL__MAILBOX=hoanghaothien000@gmail.com
```

| Biến | Ý nghĩa |
| --- | --- |
| `GMAIL__CLIENT_ID` | Định danh OAuth client của ứng dụng ATS, không phải email hay tài khoản người dùng. |
| `GMAIL__CLIENT_SECRET` | Bí mật của OAuth client, dùng tại backend trong quá trình trao đổi mã cấp quyền; không phải mật khẩu Gmail. |
| `GMAIL__REDIRECT_URI` | URL callback Google đưa trình duyệt quay lại sau bước đồng ý cấp quyền. Phải khớp chính xác URI đã đăng ký trong Google Cloud. |
| `GMAIL__MAILBOX` | Hộp thư tuyển dụng mong muốn kết nối; chỉ điền địa chỉ không tự cấp quyền đọc thư. |

Backend đã có `GmailConfig` trong `src/core/config.py`, truy cập qua `settings.gmail`; Client Secret dùng kiểu Secret để che giá trị khi hiển thị cấu hình. `.env.example` chứa giá trị mẫu, không chứa credentials thật. Không đặt mật khẩu Gmail vào các biến này.

## 6. Callback khác địa chỉ nhận CV như thế nào?

Địa chỉ nhận CV là **Gmail**. Callback là **API backend nhận phản hồi cấp quyền từ Google**, không nhận email ứng tuyển.

Luồng cấp quyền dự kiến:

1. HR Manager bắt đầu kết nối Gmail từ ATS.
2. Trình duyệt mở Google; chủ hộp thư đăng nhập Gmail và đồng ý cấp quyền đọc thư.
3. Google chuyển trình duyệt về callback, kèm mã cấp quyền.
4. Backend nhận mã, đổi lấy token và lưu kết nối để truy cập Gmail.
5. Sau khi kết nối thành công mới đồng bộ thư, lấy CV và xử lý hồ sơ.

### Khi deploy

```text
Local:
http://localhost:8000/api/v1/email-cv/oauth/callback

Ví dụ deploy:
https://api.tenmiencuaban.com/api/v1/email-cv/oauth/callback
```

URL deploy trên chỉ là ví dụ. Khi có tên miền thật, thêm URL vào **Authorized redirect URIs** và đặt cùng giá trị trong cấu hình backend của môi trường deploy. Có thể giữ cả URI local và deploy trong Google Cloud. Gmail nhận CV không cần đổi khi deploy; dùng HTTPS cho callback triển khai thực tế.

## 7. Trạng thái hiện tại và bước tiếp theo

- Đã cấu hình Google Cloud theo các bước trên.
- Backend đã có API bắt đầu OAuth, callback, kiểm tra đúng hộp thư, lưu token mã hóa và API trạng thái/làm mới token khi hết hạn.
- Cần có `GMAIL__TOKEN_ENCRYPTION_KEY` và migration Gmail. Cách cấu hình/test cụ thể tại [api.md](api.md).
- Chưa cấp quyền thật thì hộp thư vẫn chưa kết nối; người quản trị cần thực hiện luồng đồng ý quyền trong trình duyệt.
- Đã có API đồng bộ thủ công, tải CV từ Gmail lên S3; xem [hướng dẫn đồng bộ](sync.md). Chưa phân loại JD, chưa tự chạy AI hay đồng bộ định kỳ.

## 8. Tài liệu Google để đọc lại

- [Gmail Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python): bật API, cấu hình consent và scope; mẫu quickstart dùng Desktop app, còn dự án này đã chọn Web application.
- [OAuth 2.0 for Web Server Applications](https://developers.google.com/identity/protocols/oauth2/web-server): luồng callback, trao đổi mã và refresh token/offline access.
- [Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes): phạm vi truy cập và phân loại quyền.
- [Manage OAuth Clients](https://support.google.com/cloud/answer/15549257): cấu hình client và tùy chọn AI agent.
- [Gmail API usage limits](https://developers.google.com/workspace/gmail/api/reference/quota): quota và ngưỡng sử dụng.


## Chạy đồng bộ nền

Áp dụng migration gmail_sync_states trước khi bật worker. Mặc định GMAIL__AUTO_SYNC_ENABLED=true, chu kỳ 24 giờ (86400 giây), batch 10. Kết nối OAuth bằng HR Manager như cũ; worker tự chạy theo lifespan BE. Xem [hướng dẫn cấu hình và DB](auto-sync.md).
