Đối chiếu trực tiếp nội dung **JD** với từng **CV** cho thấy **rất nhiều mục báo là "thiếu" hoặc "chỉ khai báo" thực chất có xuất hiện trong CV**, chứng tỏ **bước extraction (hoặc chuẩn hóa/map từ khóa sau extraction) đang bị sai hoặc thiếu sót**.

---

### 1. Các lỗi extraction / mapping rõ rệt nhất trên từng CV

* **Phạm Minh Khoa (`CV_01_100`):**
* Báo thiếu **`restfulapi`** và đánh dấu `html5, css3, or:Styling Libraries` là "chỉ khai báo". Thực tế CV có ghi rõ tích hợp `RESTful API` qua tài liệu Swagger, đồng thời đã dùng `Tailwind CSS`, `Ant Design` và `Shadcn UI` cho cả UI Component lẫn dự án `TalentFlow ATS Dashboard`.




* **Nguyễn Thảo Vy (`CV_02_90`):**
* Báo thiếu **`restfulapi`** và đánh dấu `html5, css3` là "chỉ khai báo". Thực tế CV có *"Tích hợp RESTful API, xử lý phân quyền người dùng với JWT và Axios interceptors"* và *"tích hợp API dựa trên tài liệu Swagger"*. (Việc thiếu `nextjs` và `websocket` là đúng vì CV dùng React 18 + Vite + Redux Toolkit/RTK Query + Chart.js).




* **Trần Đức Anh (`CV_03_80`):**
* Báo thiếu **`restfulapi`** và đánh dấu `html5, css3` là "chỉ khai báo". Thực tế CV ghi *"Tích hợp hơn 40 endpoints RESTful API bằng Axios"* và dùng `CSS Modules` / `SCSS` / `Material UI`.




* **Lê Hoàng Nam (`CV_04_70`):**
* Báo thiếu **`restfulapi`** và **`or:Styling Libraries`**. Thực tế CV có *"Tích hợp API đăng nhập, phân trang, tìm kiếm và upload file từ Backend qua Axios"* và sử dụng `Ant Design` lẫn `Tailwind CSS`.




* **Đỗ Quang Huy (`CV_06_50`):**
* Báo thiếu **`javascript`** và **`or:State Management`**. Thực tế CV có liệt kê `JavaScript (ES6+)` và sử dụng `Pinia` (state management của hệ sinh thái Vue).




* **Bùi Ngọc Lan (`CV_07_40`):**
* Báo thiếu **`or:Styling Libraries`** dù CV có `Bootstrap`. Ngoài ra CV này đang có `processing_status: failed` (`Extraction was interrupted`), nên dữ liệu trích xuất bị đứt quãng.




* **Vũ Thị Mai Anh (`CV_05_60`):**
* Báo thiếu **`git`** dù CV có liệt kê `Git cơ bản` ở phần kỹ năng.





---

### 2. Những trường hợp báo "thiếu" nhưng thực tế là **đúng** (không phải do extract sai)

* **Thiếu `websocket` ở Thảo Vy, Đức Anh, Hoàng Nam, Mai Anh, Ngọc Lan:** Các CV này không đề cập đến WebSocket.


* **Thiếu `nextjs` ở Thảo Vy, Đức Anh, Hoàng Nam, Mai Anh, Ngọc Lan:** Các CV này dùng React thuần / Vite / Bootstrap hoặc chỉ có đồ án sinh viên, chưa có kinh nghiệm Next.js.


* **Thiếu kỹ năng Frontend ở Hoàng Gia Bảo (`CV_08_30`), Ngô Thanh Tâm (`CV_09_20`), Đặng Thu Hương (`CV_10_10`):** Đúng với thực tế hồ sơ (Java Backend, UI/UX Designer và Digital Marketing).



---

### 3. Vì sao extractor / matcher hay báo thiếu các mục này?

1. **Chưa chuẩn hóa đồng nghĩa từ khóa (Synonym / Alias Normalization):**
* `RESTful API` / `REST API` / `API endpoints qua Axios` có thể bị tách hoặc không map về token chuẩn `restfulapi`.


* `Ant Design`, `Tailwind CSS`, `Shadcn UI`, `Material UI`, `Bootstrap` đôi khi không được gom vào nhóm `or:Styling Libraries` (hoặc ngược lại, nhóm `or:...` bị parse thành một chuỗi tên kỹ năng riêng lẻ như `or:Styling Libraries` trong danh sách `missing` / `declared_only`).




2. **Phân biệt chưa chuẩn giữa "khai báo kỹ năng" và "chứng minh qua kinh nghiệm/dự án":**
* Một số kỹ năng xuất hiện ở mục kinh nghiệm/dự án (như `RESTful API` của Thảo Vy, Đức Anh, Minh Khoa) lại không nằm ở dòng liệt kê rời rạc nên extractor bỏ sót hoặc xếp nhầm trạng thái.




3. **Lỗi ngắt quãng khi trích xuất (`Extraction was interrupted`):**
* Với CV bị `failed` (như Bùi Ngọc Lan và Đặng Thu Hương), luồng trích xuất chưa hoàn tất nhưng hệ thống vẫn đẩy kết quả thiếu/lệch sang bước chấm điểm.





Nếu bạn muốn, mình có thể chỉ ra chính xác từng rule mapping/prompt (như chuẩn hóa `RESTful API`, nhóm `or:Styling Libraries` / `or:State Management` và chặn CV `failed`) để bạn chỉnh lại phần extraction cho khớp 100% với bộ CV test này.