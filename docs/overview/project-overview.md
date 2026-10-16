# Tổng quan đồ án: Smart CV Search Engine

## 1. Bài toán và mục tiêu

Các công ty tuyển dụng thu thập hàng nghìn CV từ ứng tuyển trực tiếp, giới thiệu và headhunt. Khi nhận mô tả công việc (JD) từ khách hàng, việc mở từng tệp để đọc và đối chiếu thủ công tốn nhiều thời gian.

Đồ án xây dựng ứng dụng web giúp người dùng tìm CV theo hai cách:

- **Tìm theo JD (semantic search):** nhập toàn bộ JD hoặc mô tả ngắn; hệ thống xếp hạng CV phù hợp và hiển thị điểm phù hợp.
- **Tìm theo tiêu chí (structured search):** lọc theo số năm kinh nghiệm, kỹ năng, vị trí, học vấn và các thuộc tính đã trích xuất; có thể kết hợp bộ lọc với tìm kiếm ngữ nghĩa.

Quy mô mục tiêu là **5.000–20.000 CV**, hỗ trợ **PDF có lớp văn bản và DOCX**. Giao diện dự kiến là web app React + Vite. Kế hoạch thực hiện: **8 tuần**, với ba nhóm AI, Backend và Frontend.

## 2. Đối tượng sử dụng và phạm vi

Người dùng đăng ký, đăng nhập, tải CV lên, tìm kiếm, xem chi tiết, so sánh và lưu danh sách ứng viên tiềm năng. Admin theo dõi dữ liệu đã lập chỉ mục, người dùng, lượt tìm kiếm và trạng thái xử lý; có thể quản lý CV. Hệ thống AI trích xuất dữ liệu và tạo embedding phục vụ tìm kiếm.

Thiết kế cơ sở dữ liệu hiện có phân chia dữ liệu theo `tenant`. Đặc tả chức năng bên dưới chưa quy định đầy đủ cách phân quyền giữa các tenant; đây là điểm cần thống nhất trước khi triển khai API tìm kiếm, tệp CV và dashboard.

## 3. Yêu cầu chức năng

**Must** là chức năng bắt buộc cho phạm vi đồ án; **Should** là chức năng nên có theo kế hoạch nguồn.

### FR-01 — Đăng ký, đăng nhập và xác thực

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-01.1 | Đăng ký bằng email và mật khẩu. | Must |
| FR-01.2 | Đăng nhập bằng email và mật khẩu. | Must |
| FR-01.3 | Xác thực API bằng JWT Access Token. | Must |

**Nghiệm thu:** mật khẩu được băm bằng bcrypt; access token hết hạn sau 24 giờ; token không hợp lệ hoặc hết hạn trả HTTP 401.

### FR-02 — Tải lên và xử lý CV

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-02.1 | Tải lên một hoặc nhiều CV định dạng PDF/DOCX. | Must |
| FR-02.2 | Kéo thả tệp vào vùng tải lên. | Must |
| FR-02.3 | Tự động trích xuất họ tên, email, số điện thoại, số năm kinh nghiệm, kỹ năng, học vấn, công ty và vị trí từ CV. | Must |
| FR-02.4 | Xem và chỉnh sửa dữ liệu AI đã trích xuất. | Should |
| FR-02.5 | Hiển thị trạng thái từng CV: đang xử lý, hoàn thành hoặc lỗi. | Must |

**Nghiệm thu:** chỉ nhận PDF có lớp văn bản và DOCX; tối đa **5 MB/tệp** và **50 tệp/lần**; mục tiêu parse + extract + embed **dưới 10 giây/CV**; lưu dữ liệu trích xuất dạng có cấu trúc trong DB.

Hồ sơ trích xuất mục tiêu:

| Trường | Kiểu | Nội dung |
| --- | --- | --- |
| `full_name` | string | Họ tên ứng viên. |
| `email` | string | Email. |
| `phone` | string | Số điện thoại. |
| `months_of_experience` | number | Tổng số năm kinh nghiệm. |
| `skills` | string[] | Các kỹ năng. |
| `job_titles` | string[] | Các vị trí từng đảm nhiệm/ứng tuyển. |
| `education` | string | Thông tin học vấn tổng hợp. |
| `companies` | string[] | Các công ty từng làm việc. |
| `languages` | string[] | Các ngôn ngữ. |
| `summary` | text | Tóm tắt CV khoảng 2–3 câu do AI tạo. |

Đây là **định dạng dữ liệu đầu ra mong muốn**. Lược đồ DB hiện lưu một số thông tin ở nhiều bảng quan hệ và chưa có trường `job_titles` trực tiếp; cần chốt ánh xạ dữ liệu khi thiết kế API và pipeline.

### FR-03 — Tìm kiếm ngữ nghĩa bằng JD

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-03.1 | Dán nội dung JD để tìm CV phù hợp. | Must |
| FR-03.2 | Hiển thị Matching Score dưới dạng phần trăm. | Must |
| FR-03.3 | Cho phép nhập mô tả ngắn thay cho JD đầy đủ. | Must |
| FR-03.4 | Hiển thị lý do phù hợp, làm nổi bật kỹ năng/kinh nghiệm liên quan. | Should |

**Nghiệm thu:** dùng Sentence-Transformers mã hóa JD và CV vào cùng không gian vector; trả về **Top 20** theo điểm giảm dần; điểm hiển thị trong khoảng **0–100%**; thời gian phản hồi mục tiêu **dưới 2 giây**. Cần xác định công thức chuyển độ tương đồng vector thành phần trăm trước khi công bố Matching Score cho người dùng.

### FR-04 — Tìm kiếm theo tiêu chí

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-04.1 | Lọc theo số năm kinh nghiệm tối thiểu. | Must |
| FR-04.2 | Lọc theo kỹ năng; hỗ trợ điều kiện AND/OR. | Must |
| FR-04.3 | Lọc theo vị trí. | Must |
| FR-04.4 | Kết hợp JD với bộ lọc theo tiêu chí. | Should |
| FR-04.5 | Tìm full-text trong nội dung CV. | Should |

**Nghiệm thu:** lọc bằng dữ liệu có cấu trúc trong PostgreSQL; full-text dùng `tsvector` hoặc `ILIKE`. Khi tìm kiếm kết hợp, áp dụng bộ lọc trước rồi xếp hạng ngữ nghĩa trên tập kết quả.

### FR-05 — Kết quả tìm kiếm và tương tác

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-05.1 | Hiển thị card gồm tên, vị trí, số năm kinh nghiệm, kỹ năng nổi bật và Matching Score. | Must |
| FR-05.2 | Xem dữ liệu chi tiết đã trích xuất và xem trước CV gốc. | Must |
| FR-05.3 | So sánh 2–3 CV cạnh nhau. | Should |
| FR-05.4 | Lưu CV vào shortlist cho một JD hoặc truy vấn tìm kiếm cụ thể. | Must |
| FR-05.5 | Xuất shortlist ra Excel/CSV. | Should |
| FR-05.6 | Hiển thị skeleton loading khi chờ kết quả. | Should |

**Nghiệm thu:** mỗi card hiện tối đa 5 kỹ năng nổi bật; xem PDF trong trình duyệt bằng `react-pdf` hoặc `pdfjs-dist`; bảng so sánh có 2–3 cột theo các tiêu chí kỹ năng, kinh nghiệm, học vấn; shortlist gắn với người dùng và JD/truy vấn. **Sơ đồ DB hiện chưa có bảng shortlist hoặc lịch sử tìm kiếm** nên cần bổ sung nếu triển khai các yêu cầu này.

### FR-06 — Admin dashboard

| Mã | Yêu cầu | Ưu tiên |
| --- | --- | --- |
| FR-06.1 | Xem tổng CV đã lập chỉ mục, tổng người dùng và lượt tìm kiếm mỗi ngày. | Must |
| FR-06.2 | Xem danh sách CV với phân trang và tìm nhanh. | Must |
| FR-06.3 | Xóa CV khỏi hệ thống. | Should |
| FR-06.4 | Xem trạng thái lập chỉ mục khi tải lên hàng loạt. | Must |

**Nghiệm thu:** phân biệt Admin/User qua quyền trong DB; tìm CV nhanh theo tên hoặc email; giao diện có thể polling `GET /admin/indexing/status` mỗi 5 giây. Cần thống nhất vai trò Admin toàn hệ thống với vai trò thành viên trong `userTenant` của thiết kế DB.

## 4. Yêu cầu phi chức năng

| Mã | Chỉ tiêu |
| --- | --- |
| NFR-01.1 | Semantic search theo JD phản hồi dưới 2 giây. |
| NFR-01.2 | Tìm theo bộ lọc phản hồi dưới 1 giây. |
| NFR-01.3 | Parse + extract + embed một CV dưới 10 giây. |
| NFR-01.4 | Trang web có LCP dưới 5 giây khi tải lần đầu. |
| NFR-02.1 | Tất cả API kiểm tra xác thực, trừ đăng ký và đăng nhập. |
| NFR-02.2 | Chỉ nhận PDF/DOCX và giới hạn 5 MB/tệp. |
| NFR-02.3 | Băm mật khẩu bằng bcrypt. |
| NFR-02.4 | Chỉ người dùng đã đăng nhập được truy cập tệp CV; không dùng URL công khai. |

Các chỉ tiêu thời gian cần được đo trên bộ dữ liệu, cấu hình máy chủ và kịch bản tải được ghi lại khi nghiệm thu.

## 5. Kiến trúc dự kiến

Backend và module AI chạy trong cùng một service FastAPI. Xử lý CV sau khi tải lên dự kiến dùng FastAPI `BackgroundTasks`. Môi trường Docker Compose dự kiến có **3 container**: ứng dụng FastAPI, PostgreSQL và Qdrant. Tệp CV gốc lưu trên local disk gắn Docker volume; PostgreSQL lưu dữ liệu có cấu trúc; Qdrant phục vụ truy vấn vector.

### Luồng lập chỉ mục CV

```mermaid
flowchart LR
    A[Upload PDF/DOCX] --> B[Kiểm tra tệp và lưu tệp gốc]
    B --> C[Tạo CV và trạng thái đang xử lý]
    C --> D[BackgroundTask: parse văn bản]
    D --> E[Trích xuất hồ sơ và tóm tắt]
    E --> F[Lưu dữ liệu có cấu trúc vào PostgreSQL]
    E --> G[Tạo embedding và lưu vào Qdrant]
    F --> H[Cập nhật trạng thái và lịch sử xử lý]
    G --> H
```

### Luồng tìm kiếm

```mermaid
flowchart LR
    A[JD hoặc mô tả ngắn] --> B[Encode thành vector]
    B --> C[Truy vấn Qdrant]
    D[Bộ lọc kỹ năng, kinh nghiệm, vị trí] --> E[Lọc dữ liệu PostgreSQL]
    C --> F[Kết hợp kết quả và xếp hạng]
    E --> F
    F --> G[Top CV, điểm và thông tin hiển thị]
```

Với tìm kiếm kết hợp, yêu cầu là **lọc trước, xếp hạng sau**; chi tiết đồng bộ định danh CV giữa PostgreSQL và Qdrant cần được thiết kế khi triển khai. `BackgroundTasks` là lựa chọn trong kế hoạch ban đầu; khả năng đáp ứng tải hàng loạt 50 CV/lần và xử lý lỗi cần được kiểm chứng.

### Công nghệ dự kiến

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Parse CV | PyMuPDF, python-docx | Trích xuất văn bản từ PDF/DOCX. |
| Trích xuất thông tin | spaCy + quy tắc tùy chỉnh hoặc underthesea | Nhận diện thông tin ứng viên, kỹ năng, kinh nghiệm. |
| Embedding | Sentence-Transformers (`all-MiniLM-L6-v2`) | Mã hóa CV/JD thành vector 384 chiều. |
| Backend | FastAPI, SQLAlchemy, Alembic | API và quản lý schema DB. |
| Dữ liệu quan hệ | PostgreSQL | Người dùng, hồ sơ CV, shortlist và lịch sử theo kế hoạch. |
| Tìm kiếm vector | Qdrant | Lưu embedding và tìm CV tương tự. |
| Lưu tệp | Local disk qua Docker volume | Lưu CV gốc. |
| Frontend | React 18 + Vite, Axios, TanStack Query | Giao diện và truy cập API. |
| Thành phần UI | `react-pdf`, `react-select` | Xem PDF và chọn nhiều kỹ năng. |
| Triển khai | Docker Compose | Chạy app, PostgreSQL và Qdrant. |

## 6. Kế hoạch thực hiện 8 tuần

### Nhóm AI (2–3 người)

| Tuần | Công việc và đầu ra |
| --- | --- |
| W1 | Thử PyMuPDF/python-docx trên 20 CV đa định dạng; demo tệp → văn bản. |
| W2 | Trích xuất tên, email, điện thoại, kỹ năng, kinh nghiệm, học vấn, công ty bằng spaCy hoặc regex + heuristics; tạo `extract_cv_profile(text)`. |
| W3 | Thử Sentence-Transformers trên 50 CV; tạo `embed_cv(text)` và `embed_jd(text)`. |
| W4 | Tạo tóm tắt CV 2–3 câu bằng LLM API hoặc phương pháp trích xuất câu. |
| W5–W6 | Batch indexing 5.000–20.000 CV: parse, trích xuất, embedding, ghi PostgreSQL/Qdrant. |
| W7–W8 | Đánh giá trên 20 JD, tinh chỉnh trích xuất CV tiếng Việt; báo cáo Precision@10 và các lỗi trích xuất. |

### Nhóm Backend (2–3 người)

| Tuần | Công việc và đầu ra |
| --- | --- |
| W1 | Chuẩn bị FastAPI, Docker Compose và migration; thiết kế schema cho user, CV, shortlist, lịch sử. |
| W2 | Đăng ký/đăng nhập/JWT; API upload và khởi chạy xử lý nền. |
| W3 | Tích hợp parse, trích xuất, embedding; API trạng thái và hồ sơ CV. |
| W4 | API semantic search bằng JD và Qdrant. |
| W5 | API lọc theo kỹ năng/kinh nghiệm/vị trí và tìm kiếm kết hợp. |
| W6 | Shortlist, lịch sử tìm kiếm, phục vụ tệp CV và thống kê admin. |
| W7 | Xuất CSV/Excel, hoàn thiện Swagger và sửa lỗi tích hợp. |
| W8 | Kiểm thử tích hợp và xử lý tệp lỗi, tệp rỗng, lỗi encoding, truy vấn rỗng. |

### Nhóm Frontend (2–3 người)

| Tuần | Công việc và đầu ra |
| --- | --- |
| W1 | Tạo React + Vite và bộ thành phần giao diện cơ bản. |
| W2 | Trang đăng nhập/đăng ký và tải CV bằng kéo thả, tiến trình, trạng thái. |
| W3 | Trang tìm kiếm theo JD và theo tiêu chí. |
| W4 | Card kết quả, phân trang và skeleton loading. |
| W5 | Trang chi tiết CV, PDF viewer và nút thêm shortlist. |
| W6 | Trang shortlist, xuất CSV và so sánh 2–3 CV. |
| W7 | Dashboard admin, trạng thái indexing và giao diện mobile. |
| W8 | Sửa lỗi, tối ưu tải trang và chuẩn bị demo. |

Các endpoint nêu trong kế hoạch (`/auth/*`, `/cv/*`, `/search/*`, `/shortlist`, `/history`, `/admin/*`) là **đầu ra dự kiến**, chưa phải API hiện có trong backend.

## 7. Mốc nghiệm thu

### Tuần 4 — Đánh giá giữa kỳ

- Đăng ký, đăng nhập và JWT hoạt động.
- Tải PDF lên và tự trích xuất tên, kỹ năng, số năm kinh nghiệm.
- Tìm bằng JD trên ít nhất 500 CV cho kết quả có ý nghĩa.
- Frontend hiển thị kết quả dạng card.
- Chạy hệ thống qua Docker Compose bằng một lệnh.

### Tuần 8 — Demo cuối kỳ

- Cả semantic search và keyword filter hoạt động; ít nhất **5.000 CV** được lập chỉ mục.
- Thời gian tìm kiếm dưới **2 giây** theo kịch bản đo đã công bố.
- Trích xuất đúng ít nhất **70% thông tin** trên bộ **100 CV mẫu**; cần định nghĩa cách tính tỷ lệ này trước khi đo.
- Kéo thả tệp và trạng thái xử lý hoạt động; PDF viewer hiển thị CV gốc.
- Shortlist cho phép lưu, xem và xuất CSV; so sánh CV cạnh nhau.
- Admin dashboard có thống kê và trạng thái indexing; giao diện thích ứng mobile.
- Có tài liệu Swagger và README.

## 8. Rủi ro và hướng xử lý

| Mã | Rủi ro | Hướng xử lý trong kế hoạch |
| --- | --- | --- |
| R1 | PDF một/hai cột, đồ họa hoặc bản scan gây khó parse. | Giới hạn PDF có lớp văn bản và DOCX; nêu rõ trong hướng dẫn upload. |
| R2 | Trích xuất sai, nhất là số năm kinh nghiệm. | Kết hợp regex, heuristics và cho người dùng sửa dữ liệu trích xuất. |
| R3 | Thiếu CV thật vì chứa dữ liệu cá nhân. | Dùng dữ liệu công khai phù hợp và CV giả lập; ẩn danh dữ liệu nội bộ trước khi dùng. |
| R4 | Ba nhóm tích hợp chậm. | Backend cung cấp mock API và Swagger sớm; Frontend dùng dữ liệu mock. |
| R5 | Trích xuất CV tiếng Việt khó hơn. | Ưu tiên thử nghiệm tiếng Anh, sau đó dùng công cụ tiếng Việt/quy tắc và đo riêng chất lượng. |

Nguồn dữ liệu **gợi ý** trong bản kế hoạch: Resume Dataset (~2.400 CV), UpdatedResumeDataSet (~960 CV), CV giả lập để mở rộng tập dữ liệu và CV nội bộ đã ẩn danh nếu được phép sử dụng. Số lượng, quyền sử dụng và chất lượng của từng nguồn cần được kiểm tra trước khi đưa vào bộ dữ liệu chính thức.

## 9. Đối chiếu với thiết kế DB và mã nguồn hiện tại

Tài liệu [thiết kế cơ sở dữ liệu](database-design.md) hiện có 15 bảng cho tenant, user, candidate, CV, nội dung CV và lịch sử xử lý. Kế hoạch đồ án ở trên còn cần dữ liệu cho **shortlist, lịch sử tìm kiếm và embedding trong Qdrant**. Cần bổ sung thiết kế các phần này và xác định ánh xạ giữa `CV Profile` trích xuất với các bảng CV.

Backend hiện mới đăng ký health check và CRUD users; các luồng xác thực JWT, upload CV, AI, search, shortlist và dashboard trong tài liệu này là **yêu cầu mục tiêu**, chưa phải tính năng đã hoàn thành. Chi tiết nghiệp vụ hiện có tại [tổng quan nghiệp vụ](business.md), [AI](../ai/business.md) và [xác thực](../authen/business.md).
