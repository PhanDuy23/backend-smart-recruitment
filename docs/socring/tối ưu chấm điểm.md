Dưới đây là bản đặc tả kỹ thuật tổng hợp các lỗ hổng trong **JD Extraction Prompt**, **Scoring Engine (luật chấm điểm)** và **Penalty/Depth Evaluation** kèm hướng xử lý cụ thể để bạn giao trực tiếp cho coding agent cập nhật hệ thống.

---

## TÀI LIỆU ĐẶC TẢ LỖI & HƯỚNG CẢI THIỆN HỆ THỐNG CHẤM ĐIỂM CV

### 1. Vấn đề tại bước Trích xuất JD (JD Extraction Prompt) & Ánh xạ Kỹ năng

* **Hiện trạng lỗi:**
* JD liệt kê các nhóm kỹ năng thay thế theo logic `OR` (ví dụ: *thành thạo ít nhất một ngôn ngữ/framework: C#/.NET Core, Java/Spring Boot, Node.js/NestJS, Python/FastAPI, hoặc Go/Gin*).
* Tuy nhiên, LLM trích xuất JD đang đổ toàn bộ các từ khóa này vào một mảng phẳng `must_have_skills` (`13` kỹ năng), biến logic `OR` (chọn 1 stack) thành `AND` (bắt buộc có tất cả stack).
* Hệ quả: Mọi ứng viên chuyên sâu một hệ sinh thái đều bị đánh giá là thiếu 5–11 kỹ năng bắt buộc và bị trừ thẳng `-30.0` penalty.


* **Hướng cải thiện cho Coding Agent:**
* **Cập nhật Schema & Prompt trích xuất JD:** Tách `must_have_skills` thành 2 cấu trúc rõ ràng:
1. `core_must_have_skills` (logic `AND`): Các kỹ năng nền tảng mọi ứng viên đều phải có (ví dụ: `RESTful API`, `SQL/Relational Database`, `Git`).
2. `skill_alternatives` / `or_groups` (logic `OR` — danh sách các nhóm kỹ năng thay thế, mỗi nhóm có `min_required = 1`): Ví dụ `[{"group_name": "Backend Stack", "min_match": 1, "options": [["csharp", "dotnet"], ["java", "spring"], ["nodejs", "nestjs"], ["python", "fastapi"], ["golang", "gin"]]}]`.


* **Cập nhật Logic tính tỷ lệ `must-have proven`:** Một `or_group` được tính là **đạt (proven)** ngay khi ứng viên chứng minh được ít nhất 1 nhánh (`option`) trong nhóm đó; các nhánh không chọn không được đưa vào danh sách `missing_must_have`.



---

### 2. Vấn đề ở Hệ thống Khấu trừ Penalty (Double-Penalization & Ngưỡng quá gắt)

* **Hiện trạng lỗi:**
* **Đánh thuế hai lần (Double Penalty):** Thiếu kỹ năng bắt buộc vừa làm giảm trực tiếp điểm `Kỹ năng kỹ thuật` (`30%`), vừa bị trừ thêm `-30.0` điểm tuyệt đối vào tổng điểm.
* **Mức phạt cứng `-30.0` quá lớn:** Khiến điểm tổng của ngay cả CV khớp chuẩn nhất cũng chỉ còn `33.0 / 100`, nén toàn bộ dải điểm của các ứng viên xuống vùng `1.3 – 33.0`, làm mất ý nghĩa của thang điểm `0–100`.
* **Phạt "Nhồi từ khóa" (`-5.0`) sai ngữ cảnh:** Ở CV của Lê Hoàng Nam (Manual QA/IT Support), hệ thống báo *"3 mục chưa được đánh giá chiều sâu"* nhưng vẫn gán lỗi *"Kỹ năng thiếu bằng chứng / Nhồi từ khóa (-5.0)"* dù CV chỉ liệt kê kỹ năng ở mức cơ bản.


* **Hướng cải thiện cho Coding Agent:**
* **Thay penalty cứng bằng penalty theo tỷ lệ (Proportional Penalty) có trần (Cap):**
* Chỉ tính penalty thiếu kỹ năng dựa trên `core_must_have_skills` và các `or_groups` không đạt nhánh nào.
* Giảm mức trừ tối đa cho thiếu kỹ năng từ `-30.0` xuống khoảng `-12.0` đến `-15.0` (tính theo công thức `missing_ratio * max_penalty`), tránh việc điểm thành phần đã thấp lại bị trừ chồng thêm một cục lớn.


* **Chỉ kích hoạt penalty "Nhồi từ khóa" khi đủ điều kiện:** Chỉ áp dụng phạt thiếu bằng chứng khi (a) bước `depth_evaluation` đã chạy hoàn tất 100% các mục, VÀ (b) CV khai báo nhiều kỹ năng nâng cao nhưng không có bất kỳ ngữ cảnh dự án/kinh nghiệm nào đi kèm.



---

### 3. Phân tích & Cải thiện từng tiêu chí chấm điểm

#### A. Kỹ năng kỹ thuật (`30%`)

* **Vấn đề:** Điểm bị kéo tụt do chia mẫu số cho cả các framework thuộc ngôn ngữ khác (`7/13` ở CV Duy, `5/13` ở CV Hoàng). Ngoài ra, các kỹ năng như `FastAPI` có xuất hiện trong phần Dự án của CV Nguyễn Minh Hoàng nhưng vẫn bị gắn nhãn `chỉ khai báo`.
* **Hướng cải thiện:**
* Tính điểm dựa trên `core_must_have_skills` + số `or_groups` thỏa mãn.
* Khi kiểm tra `proven` vs `declared_only`, cần quét đồng thời cả mục `work_experience` lẫn `projects` (đặc biệt quan trọng với cấp độ Junior/Fresher).



#### B. Chiều sâu kinh nghiệm (`35%`) & Lỗi `depth_evaluation`

* **Vấn đề:**
* **Lỗi bỏ sót đánh giá (`un-evaluated items`):** Ở CV Lê Hoàng Nam, có 3 mục kinh nghiệm/dự án bị bỏ qua bước đánh giá chiều sâu và gán điểm mặc định, gây sai lệch thứ hạng (làm CV 30% của Nam đạt `25.6`, cao hơn CV 50% của Trần Quốc Bảo chỉ đạt `16.3`).
* **Thang đo chiều sâu chưa phản ánh đúng cấp bậc Junior:** CV Phan Văn Duy có kinh nghiệm thực tế multi-tenant (`C#`, `ABP`, `PostgreSQL`, `Redis`, `Hangfire`) và dự án `FastAPI + pgvector` nhưng điểm `avg top-3` chỉ đạt `66.2` (tổng tiêu chí `62.5`).


* **Hướng cải thiện:**
* **Đảm bảo tính toàn vẹn pipeline:** Bắt buộc `depth_evaluation` chạy đầy đủ cho mọi item trong `work_experience` và `projects` trước khi tổng hợp điểm (thêm cơ chế retry nếu LLM trả thiếu item).
* **Hiệu chỉnh rubric chấm chiều sâu theo Level của JD:** Với JD cấp Junior (1–2 năm), nếu ứng viên đã tham gia thiết kế API, tối ưu truy vấn DB, dùng cache/background job và triển khai thực tế, điểm chiều sâu phải nằm ở vùng `80–90+`, thay vì áp chuẩn đánh giá của Senior/Architect.
* **Phân biệt rõ kinh nghiệm đúng vai trò vs trái vai trò:** Kinh nghiệm Manual QA / IT Support (như CV Nam) khi ứng tuyển Backend Developer phải có hệ số liên quan (`role_relevance_factor`) thấp hơn so với Web/Backend Intern (như CV Bảo), tránh trường hợp CV 30% vượt điểm CV 50%.



#### C. Phù hợp lĩnh vực / Technical Focus (`15%`)

* **Vấn đề:** Tương đối ổn (`92.0` cho Duy, `68.0` cho Hoàng và Bảo). Tuy nhiên, CV Phan Văn Duy có đề cập `CI/CD` ở phần Kỹ năng nhưng bị đánh dấu thiếu ở `technical focus` do từ khóa này chưa xuất hiện trong mô tả chi tiết công việc.
* **Hướng cải thiện:** Kết hợp cả ngữ nghĩa từ `skills` và `experience/projects` khi đối chiếu `technical_focus`, phân mức độ `proven` (100% trọng số mục) và `mentioned` (50% trọng số mục) thay vì đánh rớt hoàn toàn (`0%`).

#### D. Học vấn (`10%`) & Ngoại ngữ / Chứng chỉ (`10%`)

* **Vấn đề:** Khi JD không yêu cầu học vấn hoặc chứng chỉ cụ thể, hệ thống đang gán cứng `Học vấn = 75.0` và `Ngoại ngữ & Chứng chỉ = 90.0` (`lang=100.0, cert=75.0`) cho cả 4 CV. Điều này tạo ra một khoản điểm nền cố định (`+16.5` điểm) giống hệt nhau, làm giảm độ nhạy phân biệt giữa các ứng viên.
* **Hướng cải thiện:**
* **Tái phân bổ trọng số động (Dynamic Weight Redistribution):** Khi JD không yêu cầu `education` hoặc `certifications`, tự động chuyển trọng số của mục không yêu cầu đó sang `Kỹ năng kỹ thuật` và `Chiều sâu kinh nghiệm` (ví dụ tăng trọng số Kỹ năng lên `35%` và Kinh nghiệm lên `45%`) thay vì gán điểm mặc định cố định.



---

### 4. Tiêu chuẩn nghiệm thu (Acceptance Criteria) sau khi sửa code

Sau khi agent cập nhật logic, chạy lại bộ 4 CV mẫu với cùng bản JD Junior Backend Developer và kiểm tra các điều kiện sau:

1. **Không còn penalty ảo:** CV của Phan Văn Duy không bị trừ điểm vì thiếu `Java/Spring`, `Node.js/NestJS` hay `Go/Gin`.
2. **Không còn item bị bỏ sót `depth_evaluation`:** Tất cả các mục kinh nghiệm/dự án đều có điểm đánh giá chiều sâu thực tế.
3. **Phân tầng điểm số chuẩn xác và trải đều thang 100:**
* **CV 100% (Phan Văn Duy):** `~85 – 95 / 100`
* **CV 70% (Nguyễn Minh Hoàng):** `~65 – 75 / 100`
* **CV 50% (Trần Quốc Bảo):** `~45 – 55 / 100`
* **CV 30% (Lê Hoàng Nam):** `~20 – 30 / 100`