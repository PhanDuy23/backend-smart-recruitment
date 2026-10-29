# Tổng quan đồ án: Smart Recruitment — Hệ thống quản lý tuyển dụng tích hợp AI

## 1. Bài toán, mục tiêu và phạm vi

Hệ thống quản lý toàn bộ quy trình tuyển dụng của doanh nghiệp: tiếp nhận nhu cầu, hoàn thiện JD, đăng tuyển, tiếp nhận và sàng lọc CV, tổ chức phỏng vấn, xét duyệt kết quả, gửi Offer, tiếp nhận nhân viên mới và đóng vị trí tuyển dụng.

AI hỗ trợ trích xuất CV, tìm kiếm, so khớp CV với JD và giải thích kết quả. Tìm kiếm CV là một chức năng trong quy trình tổng thể. Quyết định sàng lọc, đánh giá chuyên môn, tuyển chọn và phê duyệt thuộc về người có thẩm quyền.

Mục tiêu:

- Tập trung yêu cầu tuyển dụng, JD, ứng viên, hồ sơ ứng tuyển và lịch sử xử lý.
- Phối hợp giữa HR, Hiring Manager (HM), Interviewer và người phê duyệt.
- Nhận CV từ website, email/Gmail, nền tảng tuyển dụng và upload thủ công; lưu nguồn ứng viên.
- Giảm nhập liệu và thời gian sàng lọc bằng AI, cho phép kiểm tra và sửa kết quả.
- Theo dõi từng vị trí, vòng phỏng vấn, Offer, phản hồi và checklist tiếp nhận.
- Lưu Talent Pool, thống kê hiệu quả tuyển dụng và số tuyển thành công.

Phạm vi kết thúc ở xác nhận ứng viên bắt đầu làm việc thực tế. Bảng lương, chấm công và vận hành nhân sự sau tuyển dụng nằm ngoài phạm vi. Chia sẻ tin lên nền tảng bên ngoài không mặc định đồng nghĩa tích hợp API với từng nền tảng.

Đây là **nghiệp vụ mục tiêu**, không khẳng định mọi chức năng đã triển khai. Hiện trạng mã nguồn/database được tách riêng ở mục 9.

## 2. Luồng hoạt động nghiệp vụ tổng thể

### Giai đoạn 1. Tiếp nhận và đăng tuyển dụng

Bước 1. HM tạo yêu cầu tuyển dụng

- HM đăng nhập vào hệ thống.
- Tạo yêu cầu tuyển dụng, nhập các thông tin cơ bản: vị trí, số lượng cần tuyển, nhiệm vụ công việc, kỹ năng, kinh nghiệm, mức lương đề xuất.
- HM có thể nhập JD sơ bộ hoặc sử dụng JD đã có.
- Gửi yêu cầu cho HR.

Bước 2. HR tiếp nhận và hoàn thiện JD

- HR nhận thông báo về yêu cầu tuyển dụng mới.
- Xem và kiểm tra thông tin HM cung cấp.
- Nếu thiếu thông tin, HR yêu cầu HM bổ sung.
- HR chỉnh sửa và chuẩn hóa JD, bổ sung chế độ đãi ngộ, hình thức làm việc, địa điểm, quy trình ứng tuyển.
- Gửi lại HM xác nhận yêu cầu chuyên môn nếu cần.
- Yêu cầu tuyển dụng được phê duyệt theo thẩm quyền trước khi đăng tuyển.

Bước 3. HR đăng tin tuyển dụng

- HR tạo tin tuyển dụng từ JD đã hoàn thiện.
- Thiết lập thời gian nhận hồ sơ, số lượng cần tuyển và nguồn tuyển dụng.
- Đăng tin trên website hoặc chia sẻ qua các nền tảng tuyển dụng.
- Hệ thống cập nhật trạng thái vị trí thành Đang tuyển dụng.

### Giai đoạn 2. Tiếp nhận và sàng lọc hồ sơ

Bước 4. HR tiếp nhận CV

- Ứng viên gửi CV qua website, email hoặc nền tảng tuyển dụng.
- HR cũng có thể upload CV thủ công hoặc upload nhiều CV cùng lúc.
- Hệ thống lưu CV và thông tin nguồn ứng viên.
- AI tự động trích xuất thông tin cá nhân, kỹ năng, kinh nghiệm, học vấn.
- Hệ thống phát hiện các hồ sơ có khả năng trùng lặp để HR kiểm tra.

Bước 5. HR đánh giá và sàng lọc CV

- HR truy cập danh sách ứng viên của vị trí tuyển dụng.
- Hệ thống AI so khớp CV với JD, tính điểm phù hợp và giải thích kết quả.
- HR xem CV gốc, kết quả AI và các tiêu chí tuyển dụng.
- HR quyết định:
    - Đạt: Chuyển ứng viên sang bước liên hệ và sắp xếp phỏng vấn.
    - Không đạt: Lưu lý do và cập nhật trạng thái.
    - Cần xem xét: Chuyển HM đánh giá thêm hoặc đưa vào danh sách chờ.
- Ứng viên phù hợp nhưng chưa được tuyển có thể được lưu vào Talent Pool.

### Giai đoạn 3. Tổ chức phỏng vấn

Bước 6. HR liên hệ và đặt lịch phỏng vấn

- HR chọn ứng viên vượt qua vòng sàng lọc.
- Chọn vòng phỏng vấn, người phỏng vấn, thời gian và hình thức phỏng vấn.
- Hệ thống kiểm tra xung đột lịch của người phỏng vấn.
- HR gửi email mời phỏng vấn.
- Ứng viên phản hồi:
    - Xác nhận: Lịch phỏng vấn được chốt.
    - Yêu cầu đổi lịch: HR sắp xếp lại.
    - Từ chối: HR ghi nhận và xử lý trạng thái ứng tuyển.
- Hệ thống gửi thông báo lịch phỏng vấn đến những người liên quan.

Bước 7. Interviewer chuẩn bị và thực hiện phỏng vấn

- Interviewer đăng nhập hệ thống.
- Xem danh sách lịch phỏng vấn được phân công.
- Truy cập CV, JD, thông tin ứng viên và kết quả sàng lọc cần thiết.
- Xem bộ tiêu chí đánh giá ứng viên.
- Thực hiện phỏng vấn trực tiếp hoặc trực tuyến.

Bước 8. Interviewer ghi nhận kết quả phỏng vấn

- Sau phỏng vấn, Interviewer mở phiếu đánh giá trên hệ thống.
- Chấm điểm các tiêu chí như chuyên môn, kinh nghiệm, kỹ năng, khả năng giao tiếp.
- Ghi chú điểm mạnh, điểm yếu và những vấn đề cần xác minh thêm.
- Đưa ra đề xuất: Đạt, Không đạt hoặc Cần phỏng vấn bổ sung.
- Gửi kết quả đánh giá cho HM.
- Hệ thống lưu toàn bộ kết quả và lịch sử đánh giá.

### Giai đoạn 4. Xét duyệt kết quả tuyển dụng

Bước 9. HM xem xét kết quả phỏng vấn

- HM nhận thông báo khi có kết quả đánh giá mới.
- Xem CV, kết quả AI, phiếu đánh giá và nhận xét từ Interviewer.
- So sánh ứng viên nếu có nhiều hồ sơ phù hợp.
- HM đưa ra quyết định:
    - Approve: Đề xuất chọn ứng viên.
    - Reject: Không lựa chọn ứng viên và ghi rõ lý do.
    - Request another interview: Yêu cầu phỏng vấn bổ sung.
- Hệ thống chuyển đề xuất tuyển ứng viên cho HR.

Bước 10. HR kiểm tra và xác nhận kết quả

- HR tiếp nhận quyết định từ HM.
- Kiểm tra lại kết quả, chỉ tiêu tuyển dụng, điều kiện tuyển và các thông tin liên quan.
- Nếu ứng viên không đạt, HR cập nhật trạng thái và gửi email thông báo theo quy trình.
- Nếu ứng viên đạt, HR chuyển sang bước chuẩn bị Offer.

Lưu ý: HM phê duyệt về mặt chuyên môn, còn HR kiểm tra tính hợp lệ và thực hiện thủ tục tuyển dụng. HR không nhất thiết có quyền phủ quyết kết quả chuyên môn của HM; quyền phê duyệt cuối cùng cần được cấu hình theo chính sách doanh nghiệp.

### Giai đoạn 5. Offer và tiếp nhận nhân sự

Bước 11. HR tạo và trình duyệt Offer

- HR tạo thư mời nhận việc, bao gồm vị trí, mức lương, phúc lợi, loại hợp đồng dự kiến và ngày bắt đầu làm việc.
- HR gửi Offer cho người có thẩm quyền phê duyệt, nếu quy trình doanh nghiệp yêu cầu.
- Nếu chưa được duyệt, Offer được điều chỉnh và trình lại.
- Sau khi được phê duyệt, HR gửi Offer đến ứng viên qua email.

Bước 12. Ứng viên phản hồi Offer

- Chấp nhận: HR xác nhận ngày nhận việc và chuyển sang thủ tục tiếp nhận.
- Thương lượng: HR trao đổi với ứng viên, điều chỉnh Offer và xin phê duyệt lại nếu thay đổi vượt thẩm quyền.
- Từ chối: HR lưu lý do, thông báo HM và xem xét ứng viên dự phòng.
- Không phản hồi: HR theo dõi hạn Offer và liên hệ nhắc nhở.

Bước 13. HR chuẩn bị tiếp nhận nhân viên mới

- HR xác nhận ngày nhận việc.
- Yêu cầu ứng viên cung cấp các giấy tờ cần thiết.
- Phối hợp các bộ phận chuẩn bị tài khoản, thiết bị và các điều kiện làm việc.
- Theo dõi checklist tiếp nhận nhân viên mới.
- Xác nhận ứng viên đã bắt đầu làm việc thực tế.

Bước 14. Hoàn tất quy trình tuyển dụng

- HR cập nhật trạng thái ứng viên thành Đã nhận việc.
- Hệ thống cập nhật số lượng tuyển thành công.
- Nếu đã tuyển đủ chỉ tiêu, HR đóng vị trí tuyển dụng.
- Nếu chưa đủ, tiếp tục tìm kiếm và xử lý các ứng viên khác.
- Dữ liệu tuyển dụng được lưu phục vụ thống kê, báo cáo và tra cứu sau này.

## 3. Đối tượng sử dụng và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Admin | Quản lý tài khoản, vai trò, quyền, cấu hình, tích hợp và giám sát hệ thống. |
| HR | Hoàn thiện JD, đăng tuyển, tiếp nhận/sàng lọc CV, quản lý lịch, email, Offer, Talent Pool và tiếp nhận nhân sự. |
| HM — Hiring Manager | Tạo nhu cầu, xác nhận chuyên môn, xem đánh giá, quyết định chuyên môn và đề xuất tuyển. |
| Interviewer | Xem lịch/hồ sơ được phân công, phỏng vấn, chấm điểm, nhận xét và đề xuất. |
| Người phê duyệt | Duyệt yêu cầu, kết quả hoặc Offer theo thẩm quyền; có thể là HM hoặc người được phân quyền khác. |
| Ứng viên | Gửi CV, phản hồi lịch/Offer, cung cấp giấy tờ và xác nhận nhận việc. |

Ứng viên là đối tượng nghiệp vụ, không mặc định là tài khoản nội bộ trong `users`. Gửi CV qua email không bắt buộc đăng ký website; cổng/tài khoản ứng viên riêng cần được xác nhận phạm vi.

Quyền áp dụng theo hành động, vị trí phụ trách, hồ sơ được phân công và thẩm quyền phê duyệt. Một người có thể kiêm nhiệm nhiều vai trò. Admin không mặc định thay người phê duyệt nghiệp vụ.

## 4. Yêu cầu chức năng

| Mã | Nhóm chức năng | Yêu cầu chính |
| --- | --- | --- |
| FR-01 | Tài khoản và quyền | Đăng ký/đăng nhập email, xác minh email, quản lý tài khoản và cấp vai trò nội bộ bởi người có quyền. |
| FR-02 | Yêu cầu và JD | HM tạo/gửi; HR yêu cầu bổ sung, chuẩn hóa; lưu phiên bản, trao đổi và lịch sử duyệt. |
| FR-03 | Đăng tuyển | Tạo tin từ JD được duyệt; quản lý chỉ tiêu, thời hạn, nguồn, HR/HM phụ trách; mở, tạm dừng, đóng vị trí. |
| FR-04 | Tiếp nhận đa nguồn | Website, email/Gmail, nguồn ngoài và upload một/nhiều CV; lưu file, nguồn, thời điểm, vị trí ứng tuyển. |
| FR-05 | Hồ sơ và AI | Trích xuất thông tin cá nhân, kỹ năng, kinh nghiệm, học vấn, dự án, chứng chỉ, ngôn ngữ; xem/sửa, xử lý lại, cảnh báo nghi trùng. |
| FR-06 | Tìm kiếm và sàng lọc | Tìm JD/mô tả ngắn hoặc bộ lọc; xếp hạng, điểm và giải thích; xem CV gốc, so sánh; quyết định đạt/không đạt/cần xem xét, lưu lý do. |
| FR-07 | Talent Pool | Lưu ứng viên tiềm năng, nhãn, ghi chú; tìm kiếm và tái sử dụng cho vị trí phù hợp. |
| FR-08 | Lịch phỏng vấn | Nhiều vòng, phân công, kiểm tra xung đột, gửi lời mời; xác nhận, đổi lịch, từ chối và thông báo. |
| FR-09 | Đánh giá | Bộ tiêu chí, điểm, nhận xét mạnh/yếu, nội dung cần xác minh; đề xuất và gửi HM; lưu lịch sử. |
| FR-10 | Xét duyệt kết quả | HM quyết định chuyên môn; HR kiểm tra chỉ tiêu/điều kiện; lưu quyết định, người duyệt, thời điểm và lý do. |
| FR-11 | Offer | Tạo, duyệt, lưu phiên bản/điều khoản/hạn phản hồi; gửi email; theo dõi chấp nhận, thương lượng, từ chối, chưa phản hồi. |
| FR-12 | Tiếp nhận | Giấy tờ, checklist, chuẩn bị tài khoản/thiết bị; xác nhận làm việc thực tế, tăng số tuyển và đóng vị trí khi đủ chỉ tiêu. |
| FR-13 | Email và thông báo | Kết nối hộp thư tuyển dụng, nhận CV, gửi lời mời/kết quả/Offer; ghi lịch sử, lỗi và liên kết hồ sơ. |
| FR-14 | Báo cáo | Chỉ tiêu, hồ sơ theo nguồn/giai đoạn, lịch, Offer, số nhận việc, tỷ lệ chuyển đổi và thời gian tuyển. |
| FR-15 | Truy vết | Lịch sử trạng thái, phân công, đánh giá, phê duyệt, trao đổi; tra cứu theo ứng viên/vị trí/người xử lý. |

### 4.1. CV và tìm kiếm

Hỗ trợ PDF có lớp văn bản và DOCX; OCR là phạm vi mở rộng cần xác nhận. Áp dụng cùng kiểm tra loại tệp/dung lượng cho upload và file email. Giới hạn tệp, số tệp/lần và tải đồng thời phải thống nhất với cấu hình triển khai. Theo dõi chờ xử lý, đang xử lý, hoàn thành, lỗi và xử lý lại.

Kinh nghiệm tính theo **tháng** (`months_of_experience`), có thể hiển thị quy đổi sang năm/tháng; tránh cộng trùng khoảng làm việc chồng lấn. Cảnh báo trùng qua email, điện thoại hoặc nội dung file để HR kiểm tra, không tự gộp/xóa tùy ý.

Một ứng viên có nhiều CV và ứng tuyển nhiều vị trí. Sàng lọc, phỏng vấn, Offer thuộc từng **hồ sơ ứng tuyển**, không dùng một trạng thái tuyển dụng duy nhất cho toàn bộ ứng viên.

Tìm kiếm kết hợp phải lọc quyền và điều kiện trước khi xếp hạng ngữ nghĩa. Điểm AI không phải xác suất được tuyển; công thức điểm cần được định nghĩa và đánh giá. Kết quả phải truy vết tới CV, JD, phiên bản mô hình/cấu hình. HR/HM kiểm tra dữ liệu và quyết định; AI không tự loại hoặc nhận ứng viên.

### 4.2. Gmail tuyển dụng

Kết nối Gmail tách biệt với đăng ký/đăng nhập email hoặc đăng nhập Google. Chủ hộp thư cấp quyền qua OAuth, không cung cấp mật khẩu Gmail cho hệ thống. HR cấu hình hộp thư và tiêu chí nhận diện thư ứng tuyển.

Nhận thông báo hoặc kiểm tra thư định kỳ, lấy CV hợp lệ vào cùng pipeline upload. Lưu định danh thư/file để chống nhập trùng khi chạy lại. Không xác định được vị trí thì chờ HR gán. Hiển thị lỗi kết nối, hết quyền, lỗi trích xuất; gửi thư có lịch sử và chống gửi lặp. Nhận thư không đồng nghĩa CV xử lý xong hoặc web cập nhật tức thì.

## 5. Quy tắc nghiệp vụ và trạng thái

| Đối tượng | Trạng thái đề xuất |
| --- | --- |
| Yêu cầu tuyển dụng | Nháp → Gửi HR → Cần bổ sung/Hoàn thiện → Chờ duyệt → Được duyệt hoặc Từ chối. |
| Vị trí/tin tuyển dụng | Nháp → Đang tuyển → Tạm dừng hoặc Đóng. |
| Hồ sơ ứng tuyển | Tiếp nhận → Sàng lọc → Chờ xem xét/Phỏng vấn → Chờ quyết định → Chuẩn bị Offer → Chờ phản hồi Offer → Chờ nhận việc → Đã nhận việc; nhánh Không đạt hoặc Ứng viên rút/từ chối. |
| Lịch phỏng vấn | Chờ xác nhận → Đã xác nhận → Hoàn thành; nhánh Yêu cầu đổi lịch, Từ chối hoặc Hủy. |
| Offer | Nháp → Chờ duyệt → Được duyệt → Đã gửi → Chấp nhận, Thương lượng, Từ chối hoặc Hết hạn; chưa duyệt thì điều chỉnh/trình lại. |
| Tiếp nhận | Chưa bắt đầu → Đang chuẩn bị → Chờ nhận việc → Đã bắt đầu làm việc; ghi nhận không nhận việc. |

Đây là trạng thái thiết kế đề xuất, chưa phải enum hiện có. Cần chốt bảng chuyển trạng thái và quyền khi triển khai.

1. Chỉ đăng tuyển sau khi yêu cầu/JD được duyệt đúng thẩm quyền.
2. HM quyết định chuyên môn; HR kiểm tra tính hợp lệ và làm thủ tục. Không mặc định HR có quyền phủ quyết HM; người duyệt cuối theo chính sách.
3. Phỏng vấn bổ sung quay lại đặt lịch/đánh giá, giữ toàn bộ lịch sử.
4. Không chốt lịch trùng cùng người trong phạm vi lịch hệ thống quản lý; lịch ngoài cần tích hợp riêng.
5. Chỉ gửi Offer sau phê duyệt bắt buộc; thay đổi vượt quyền khi thương lượng phải duyệt lại và lưu phiên bản.
6. Chấp nhận Offer chưa là tuyển thành công. Chỉ tăng số tuyển sau xác nhận bắt đầu làm việc thực tế; thao tác lặp không tăng đếm lần nữa.
7. HR đóng vị trí khi đủ chỉ tiêu; chưa đủ tiếp tục xử lý hồ sơ. Từ chối Offer có thể dẫn tới xét ứng viên dự phòng.
8. Talent Pool tách khỏi trạng thái ứng tuyển; vị trí mới cần hồ sơ ứng tuyển và đánh giá riêng.
9. Quyết định, phê duyệt, chuyển trạng thái lưu người, thời điểm và lý do; không ghi đè mất lịch sử.

```mermaid
flowchart TD
    A[HM tạo yêu cầu] --> B[HR hoàn thiện JD và trình duyệt]
    B --> C{Được duyệt?}
    C -->|Cần sửa| B
    C -->|Có| D[HR đăng tuyển]
    D --> E[Nhận CV và AI trích xuất]
    E --> F[HR sàng lọc]
    F -->|Cần xem xét| G[HM xem thêm hoặc danh sách chờ]
    G --> F
    F -->|Không đạt| R[Lưu lý do và thông báo]
    F -->|Đạt| H[Đặt và xác nhận lịch]
    H --> I[Phỏng vấn và đánh giá]
    I --> J[HM quyết định chuyên môn]
    J -->|Phỏng vấn bổ sung| H
    J -->|Không đạt| R
    J -->|Đề xuất tuyển| K[HR kiểm tra điều kiện]
    K -->|Cần làm rõ| J
    K -->|Đủ điều kiện| L[Tạo, duyệt và gửi Offer]
    L --> M{Phản hồi Offer}
    M -->|Thương lượng| L
    M -->|Từ chối| N[Lưu lý do và xét ứng viên dự phòng]
    M -->|Chưa phản hồi| O[Theo dõi hạn và nhắc nhở]
    O --> M
    M -->|Chấp nhận| P[Chuẩn bị tiếp nhận]
    P --> Q[Xác nhận làm việc thực tế]
    Q --> S[Cập nhật số tuyển thành công]
    S --> T{Đủ chỉ tiêu?}
    T -->|Có| U[HR đóng vị trí]
    T -->|Chưa| E
    R -.-> V[Talent Pool nếu phù hợp]
    N -.-> V
```

## 6. Mô hình dữ liệu và kiến trúc định hướng

### 6.1. Nhóm dữ liệu nghiệp vụ

| Nhóm | Nội dung cần quản lý |
| --- | --- |
| Tài khoản và tổ chức | User, vai trò, quyền, phòng ban; dữ liệu dùng chung trong một doanh nghiệp. |
| Yêu cầu tuyển dụng | HM, bộ phận, chỉ tiêu, lương/ngân sách, JD và lịch sử duyệt. |
| Vị trí và tin tuyển dụng | Yêu cầu nguồn, JD được duyệt, thời hạn, kênh đăng, HR/HM và số đã tuyển. |
| Ứng viên và CV | Ứng viên, nhiều CV/file, các phần nội dung CV và embedding. |
| Hồ sơ ứng tuyển | Liên kết ứng viên với vị trí và CV sử dụng; nguồn, giai đoạn, sàng lọc, người phụ trách, lịch sử. |
| Phỏng vấn/đánh giá | Vòng, lịch, người tham gia, phản hồi, tiêu chí, phiếu chấm, đề xuất. |
| Quyết định/phê duyệt | Đối tượng, cấp duyệt, người duyệt, kết quả, lý do, thời điểm. |
| Offer | Hồ sơ ứng tuyển, điều khoản, phiên bản, phê duyệt, lịch sử gửi/phản hồi. |
| Tiếp nhận nhân sự | Ngày dự kiến/thực tế, checklist, giấy tờ, người phụ trách, xác nhận. |
| Talent Pool | Ứng viên, nhãn, ghi chú, lịch sử, vị trí quan tâm. |
| Tích hợp/thông báo | Hộp thư, ủy quyền được bảo vệ, định danh thư/file, đồng bộ, email/thông báo. |
| Nhật ký/báo cáo | Thay đổi, sự kiện tuyển dụng và dữ liệu thống kê. |

Tên bảng và khóa ngoại cho nhóm mới cần thiết kế và migration riêng; bảng trên không khẳng định dữ liệu đã tồn tại.

### 6.2. Kiến trúc

- **Frontend:** React + Vite; giao diện theo vai trò cho toàn bộ luồng tuyển dụng.
- **Backend:** FastAPI theo module/Clean Architecture; nghiệp vụ, quyền, trạng thái và tích hợp.
- **AI:** parse PDF/DOCX, trích xuất, embedding, tìm kiếm và so khớp JD.
- **Database:** PostgreSQL lưu nghiệp vụ; hướng mã nguồn hiện có dùng pgvector. Không mặc định cần Qdrant như kế hoạch cũ.
- **Lưu file:** hiện có thư mục upload; triển khai cần lưu bền vững và kiểm soát truy cập.
- **Tác vụ nền:** CV, email, nhắc lịch cần trạng thái, thử lại, chống lặp; worker/hàng đợi chốt theo tải thực tế.
- **Tích hợp:** Gmail/email; nền tảng đăng tuyển và lịch ngoài theo phạm vi được xác nhận.

Luồng CV: Nguồn tiếp nhận → Kiểm tra/lưu file → Xác định ứng viên/hồ sơ ứng tuyển → Trích xuất → HR kiểm tra → Embedding/so khớp → Sàng lọc. Trạng thái kỹ thuật của CV tách khỏi trạng thái tuyển dụng.

## 7. Yêu cầu phi chức năng

| Mã | Yêu cầu |
| --- | --- |
| NFR-01 | Xác thực/phân quyền API nội bộ; chức năng công khai như xem tin/nộp hồ sơ xác định riêng, có giới hạn truy cập phù hợp. |
| NFR-02 | Băm mật khẩu, bảo vệ token/email; không ghi bí mật hoặc toàn bộ CV vào log. |
| NFR-03 | Kiểm soát quyền xem/tải CV, đánh giá, giấy tờ, Offer; phân quyền theo vai trò và phân công. |
| NFR-04 | Tác vụ có trạng thái, thử lại có kiểm soát, không tạo trùng/gửi lặp khi chạy lại. |
| NFR-05 | Thời gian thống nhất, hiển thị đúng múi giờ; xử lý xung đột và cập nhật chỉ tiêu khi thao tác đồng thời. |
| NFR-06 | Truy vết, sao lưu/khôi phục; chính sách thời hạn lưu/xóa dữ liệu ứng viên. |
| NFR-07 | Mục tiêu tham chiếu: tìm JD dưới 2 giây, lọc dưới 1 giây; đo theo dữ liệu/cấu hình công bố. AI/email đo riêng, không cam kết tức thời. |
| NFR-08 | Kiểm thử file lỗi, thiếu dữ liệu, lỗi email, tác vụ lặp, đổi lịch, phỏng vấn bổ sung, thương lượng và không nhận việc. |

Quy mô tham chiếu tìm kiếm là 5.000–20.000 CV, chưa phải số dữ liệu hiện có hay năng lực đã xác nhận. Giới hạn upload và thời gian xử lý cần chốt theo cấu hình/phép đo thực tế.

## 8. Lộ trình triển khai và nghiệm thu đề xuất

Kế hoạch 8 tuần cũ chỉ tập trung tìm kiếm CV; cần lập lại tiến độ theo nguồn lực và phạm vi đầy đủ. Các mốc sau thể hiện thứ tự phụ thuộc, chưa ấn định thời lượng.

| Mốc | Phạm vi | Nghiệm thu chính |
| --- | --- | --- |
| M1 | Tài khoản, quyền, yêu cầu, JD, đăng tin | HM gửi; HR bổ sung/chuẩn hóa; duyệt đúng quyền rồi đăng; chặn thao tác trái quyền. |
| M2 | Tiếp nhận, AI, sàng lọc, Talent Pool | Upload/Gmail, chống trùng, gán vị trí, sửa trích xuất, so khớp và ghi quyết định. |
| M3 | Phỏng vấn, đánh giá, duyệt | Đặt/đổi lịch, kiểm tra trùng, xác nhận, chấm điểm, thêm vòng, HM quyết định và HR kiểm tra. |
| M4 | Offer và tiếp nhận | Duyệt/gửi, thương lượng/duyệt lại, phản hồi, checklist, xác nhận làm việc, tăng chỉ tiêu đúng một lần. |
| M5 | Báo cáo, hoàn thiện | Báo cáo toàn luồng, kiểm thử quyền/lỗi/lịch sử; tài liệu và demo. |

Demo thể hiện một hồ sơ từ yêu cầu tuyển dụng tới Đã nhận việc; các nhánh không đạt, đổi lịch, phỏng vấn bổ sung, từ chối/thương lượng Offer. Đánh giá trích xuất/so khớp AI riêng trên bộ dữ liệu có tiêu chí chấm rõ ràng.

## 9. Đối chiếu với mã nguồn và database hiện tại

Tại thời điểm cập nhật, mã nguồn và lần đối chiếu database trong phiên làm việc ghi nhận:

- `src/main.py` đã đăng ký router users, upload CV, danh sách CV; mô tả cũ chỉ có health check/CRUD users không còn phù hợp.
- Model user: `src/modules/users/infrastructure/persistence/models/orm.py`, lớp `UserModel`, bảng `users`; mới có vai trò `USER`, `ADMIN`, chưa đủ HR/HM/Interviewer và thẩm quyền duyệt.
- Các bảng nghiệp vụ hiện có: `users`, `candidates`, `cvs`, `cv_files`, `cv_levels`, `work_experiences`, `educations`, `projects`, `certificates`, `skills`, `cv_skills`, `languages`, `cv_languages`, `cv_embeddings`; có bảng kỹ thuật `alembic_version`.
- Có code upload/trích xuất, cấu hình Gemini, model embedding pgvector 1024 chiều định hướng BGE-M3. Có code/model không khẳng định pipeline tìm kiếm đã hoàn thiện hay đạt hiệu năng.
- `created_by`/`updated_by` trong nhóm CV chưa có khóa ngoại tới `users`; không thay thế cơ chế phân quyền.
- Upload và danh sách CV dùng dữ liệu chung toàn hệ thống; cần hoàn thiện xác thực và phân quyền theo vai trò/phân công.
- Chưa có bảng cho yêu cầu/tin tuyển dụng, hồ sơ ứng tuyển theo vị trí, lịch/đánh giá phỏng vấn, phê duyệt, Offer, checklist, Talent Pool, kết nối Gmail. Cần thiết kế và migration.

Các tài liệu [thiết kế cơ sở dữ liệu](database-design.md), [nghiệp vụ](business.md), [AI](../ai/business.md), [xác thực](../authen/business.md) cần rà soát theo phạm vi mới. Nội dung cũ về Qdrant, tiến độ và trạng thái triển khai không coi là hiện hành nếu chưa đối chiếu lại.

Bản cập nhật chỉ thay đổi tài liệu tổng quan, không thay đổi schema, migration, API hoặc cấu hình hệ thống.

> Cập nhật 28/10/2026: Phần tạo/hoàn thiện JD áp dụng [JD-FLOW-001](../jd/business.md): HM hoàn thiện chuyên môn → HR bổ sung thông tin → HR Manager duyệt → HR đăng tuyển; chưa có bước gửi lại HM xác nhận.


