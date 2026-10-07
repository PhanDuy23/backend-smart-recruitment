# Tổng quan nghiệp vụ hệ thống tuyển dụng thông minh

> Đặc tả đầy đủ của đồ án, gồm yêu cầu chức năng, chỉ tiêu nghiệm thu và kế hoạch thực hiện, nằm tại [Tổng quan đồ án Smart CV Search Engine](project-overview.md).

## 1. Bối cảnh và mục tiêu

Đồ án hướng đến một hệ thống hỗ trợ đơn vị tuyển dụng quản lý ứng viên và CV. Dữ liệu CV được lưu dưới dạng tệp và nội dung có cấu trúc để phục vụ tra cứu, đánh giá và các tác vụ AI như trích xuất thông tin hoặc tạo biểu diễn embedding. Phần mô tả này tổng hợp định hướng trong tài liệu dự án và mô hình dữ liệu; các quy tắc chưa được đặc tả cần được xác nhận trước khi triển khai.

## 2. Đối tượng và phạm vi

| Đối tượng | Vai trò dự kiến |
| --- | --- |
| Người dùng hệ thống | Có tài khoản và có thể tham gia một hoặc nhiều đơn vị. |
| Đơn vị tuyển dụng (`tenant`) | Sở hữu hồ sơ ứng viên và CV thuộc phạm vi đơn vị. |
| Ứng viên | Người có thông tin liên hệ và một hoặc nhiều CV. |
| Hệ thống xử lý AI | Thực hiện tác vụ với CV và lưu lịch sử, trạng thái, kết quả hoặc lỗi. |

Thiết kế dữ liệu hiện có tập trung vào **quản lý ứng viên và CV**. Chưa có bảng tin tuyển dụng, đơn ứng tuyển, lịch phỏng vấn hay kết quả matching trong sơ đồ DB hiện tại. Vì vậy, các chức năng này mới là định hướng rộng của sản phẩm, chưa nằm trong phạm vi dữ liệu được mô tả ở đây.

## 3. Các nhóm nghiệp vụ

### Quản lý đơn vị và người dùng

Hệ thống lưu người dùng độc lập với đơn vị tuyển dụng. Quan hệ `userTenant` xác định người dùng thuộc đơn vị nào và giữ vai trò gì **trong đơn vị đó**. Một người dùng có thể thuộc nhiều đơn vị. Giá trị vai trò và quyền cụ thể chưa được chốt trong sơ đồ DB.

### Quản lý hồ sơ ứng viên

Mỗi hồ sơ `candidate` thuộc một `tenant`, chứa thông tin cá nhân, liên hệ và các liên kết nghề nghiệp. Hệ thống cần giới hạn truy cập dữ liệu ứng viên theo đơn vị sở hữu; cơ chế phân quyền chi tiết chưa được mô tả trong tài liệu hiện tại.

### Quản lý CV

Một ứng viên có thể có nhiều CV. Mỗi CV chứa thông tin tổng quan, mức kinh nghiệm, lương kỳ vọng, thông tin tệp gốc, văn bản trích xuất và trạng thái. Nội dung CV được chia thành kỹ năng, dự án, học vấn, kinh nghiệm làm việc, chứng chỉ và ngoại ngữ. Cách tạo phiên bản CV, điều kiện thay đổi trạng thái và quy tắc xóa chưa được đặc tả.

### Xử lý CV bằng AI

Tài liệu AI nêu hai hướng xử lý: **trích xuất thông tin từ CV** và **tạo embedding cho CV**. Bảng `cvProcessing` cho phép lưu nhiều lần xử lý trên cùng một CV, gồm loại tác vụ, mô hình, trạng thái, kết quả JSON và lỗi. Thiết kế hiện chưa có bảng hoặc cột dành riêng để lưu vector embedding; định dạng đầu vào/đầu ra và cách đồng bộ kết quả AI vào các bảng nội dung CV cũng chưa được chốt.

## 4. Luồng nghiệp vụ tổng quát dự kiến

```mermaid
flowchart LR
    A[Người dùng tham gia đơn vị] --> B[Tạo hồ sơ ứng viên]
    B --> C[Thêm CV và tệp gốc]
    C --> D[Trích xuất văn bản và thông tin]
    D --> E[Lưu nội dung CV có cấu trúc]
    C --> F[Thực hiện tác vụ AI khác]
    D --> G[Ghi lịch sử xử lý]
    F --> G
```

Sơ đồ trên là luồng **dự kiến theo thiết kế dữ liệu**, chưa phải quy trình đã được hiện thực trọn vẹn. Chẳng hạn, điểm bắt đầu xử lý AI, xử lý đồng bộ hay bất đồng bộ, xác nhận dữ liệu trích xuất và xử lý lại khi thất bại đều cần được quy định thêm.

## 5. Trạng thái hiện tại và tài liệu liên quan

Mã nguồn hiện đăng ký API health và CRUD người dùng. Các module `tenant`, `candidate`, CV và tác vụ AI chưa được đăng ký thành luồng nghiệp vụ hoạt động. Xem [thiết kế cơ sở dữ liệu](database-design.md) để biết cấu trúc dữ liệu mục tiêu; xem tài liệu [AI](../ai/business.md) và [xác thực](../authen/business.md) cho các use case đang được xây dựng.
