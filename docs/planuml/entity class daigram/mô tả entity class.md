# Mô tả Entity Class — Hệ Thống Tuyển Dụng Thông Minh

Tài liệu mô tả vai trò nghiệp vụ của từng entity và quan hệ giữa chúng.  
Cấu trúc bám theo 4 file diagram: `diagram1`, `diagram2`, `diagram3` (gộp vào diagram1), `diagram4`.

---

## Diagram 1 — Người dùng, Tuyển Dụng & Vận Hành

### User
Tài khoản hệ thống. Có ba vai trò chính: `ADMIN` quản trị toàn hệ thống, `HR` phụ trách nhận hồ sơ và sàng lọc ứng viên, `HIRING_MANAGER` tạo yêu cầu tuyển dụng và ra quyết định cuối.

**Quan hệ nổi bật:**
- Một `User` tạo nhiều `JobDescription` (quan hệ aggregation — JD tồn tại độc lập).
- Một `User` được gán làm `hiringManager` hoặc `assignedHr` trong nhiều `RecruitmentSession`.
- Một `User` đăng ký lịch khả dụng qua `UserAvailabilitySchedule` để hệ thống xếp lịch phỏng vấn.
- `Notification` liên kết với `User` theo hai vai trò: `recipient` (người nhận) và `actor` (người thực hiện hành động kích hoạt thông báo).

---

### JobDescription
Mô tả công việc do Hiring Manager soạn thảo. Chứa yêu cầu kỹ năng, kinh nghiệm, hình thức làm việc. Trải qua quy trình duyệt (`parse_status`, `status`) trước khi được dùng làm cơ sở mở phiên tuyển dụng.

**Quan hệ nổi bật:**
- Sở hữu danh sách `MustHaveSkill` và `NiceToHaveSkill` (composition — kỹ năng mất theo JD).
- Sở hữu `JdApprovalEvent` ghi lại toàn bộ lịch sử duyệt/từ chối.
- Một JD là cơ sở cho nhiều `RecruitmentSession` (aggregation — session có thể tồn tại độc lập sau khi JD bị xóa).

---

### MustHaveSkill
Kỹ năng bắt buộc được khai báo trong JD. Có thêm `min_proficiency` để xác định mức độ thành thạo tối thiểu ứng viên cần đạt. Dùng làm tiêu chí lọc cứng trong pipeline đánh giá CV.

### NiceToHaveSkill
Kỹ năng mong muốn trong JD. Không phải điều kiện bắt buộc nhưng ảnh hưởng đến điểm xếp hạng ứng viên.

---

### RecruitmentSession
Một đợt tuyển dụng cụ thể gắn với một JD. Quản lý thông tin chỉ tiêu (`headcount`), deadline nộp hồ sơ, mức lương, SLA xử lý. Mỗi session có một email nhận hồ sơ riêng (`application_email`) để hệ thống tự động nhập CV qua Gmail.

**Quan hệ nổi bật:**
- Chứa tham chiếu đến `User` phụ trách (`hiringManager`, `assignedHr`) — aggregation vì User tồn tại độc lập.
- Sở hữu danh sách `UserAvailabilitySchedule` cho phiên phỏng vấn.
- Tham chiếu đến các `Offer` đã phát sinh trong đợt tuyển dụng này.

---

### JdApprovalEvent
Bản ghi lịch sử một hành động duyệt/từ chối JD. Ghi lại ai (`actor`) thực hiện hành động gì (`action`) và lý do. Dùng để audit trail quy trình phê duyệt.

---

### UserAvailabilitySchedule
Lịch khả dụng mà một `User` (HR hoặc Hiring Manager) đăng ký cho một phiên tuyển dụng. Dùng để hệ thống biết khung giờ có thể xếp lịch phỏng vấn.

**Quan hệ nổi bật:**
- Sở hữu danh sách `UserAvailabilitySlot` (composition — slot mất theo schedule).
- Được `RecruitmentSession` tham chiếu để biết lịch khả dụng của đội tuyển dụng.

### UserAvailabilitySlot
Một khung giờ cụ thể (ngày, giờ bắt đầu, giờ kết thúc) trong lịch khả dụng. Đơn vị nhỏ nhất để xếp lịch phỏng vấn.

---

### Notification
Thông báo realtime gửi đến người dùng khi có sự kiện nghiệp vụ (CV được phân loại, lịch phỏng vấn thay đổi, offer được chấp nhận...). Lưu `event_type` và `resource_id` để frontend điều hướng đúng màn hình.

**Quan hệ nổi bật:**
- `recipient` — `User` nhận thông báo.
- `actor` — `User` thực hiện hành động tạo ra sự kiện (nullable: một số sự kiện do hệ thống tự phát sinh, không có actor cụ thể).

---

### Offer
Đề xuất tuyển dụng chính thức gửi đến ứng viên sau khi CV vượt qua toàn bộ vòng sàng lọc. Lưu thông tin lương, ngày bắt đầu, loại hợp đồng, thời gian thử việc.

**Quan hệ nổi bật:**
- Gắn 1-1 với `Cv` (unique constraint `uq_offers_cv_id`) — một CV chỉ nhận đúng một Offer.
- Vòng đời phụ thuộc `Cv`: nếu CV bị xóa, Offer không thể tồn tại (`ondelete=RESTRICT`).
- Tham chiếu đến `RecruitmentSession` và `Candidate` để tra cứu ngữ cảnh.

---

## Diagram 2 — Ứng Viên & Hồ Sơ CV

### Candidate
Thông tin cá nhân của ứng viên: họ tên, email, số điện thoại, địa chỉ, ngày sinh, giới tính, các URL mạng xã hội chuyên nghiệp. Một `Candidate` có thể nộp hồ sơ cho nhiều đợt tuyển dụng khác nhau, mỗi lần là một `Cv` riêng.

---

### CvLevel
Danh mục cấp độ CV (ví dụ: Intern, Junior, Middle, Senior). Dùng để phân loại và lọc nhanh hồ sơ theo cấp độ. Tồn tại độc lập, không phụ thuộc vào bất kỳ CV cụ thể nào.

---

### Cv
Hồ sơ ứng viên trong một đợt tuyển dụng cụ thể. Là entity trung tâm của toàn bộ luồng xử lý: từ nhận hồ sơ, trích xuất thông tin bằng AI, đánh giá, phỏng vấn đến ra quyết định.

Trạng thái `processing_status` theo dõi tiến trình xử lý kỹ thuật (AI đang trích xuất hay đã xong). Trạng thái `status` theo dõi tiến trình nghiệp vụ (DRAFT → SCREENING → INTERVIEW → OFFER → HIRED/REJECTED).

**Quan hệ nổi bật:**
- Composition với toàn bộ thành phần chi tiết: `WorkExperience`, `Education`, `Project`, `Certificate`, `CvFile` — tất cả mất theo khi CV bị xóa.
- Sở hữu `ProvenSkill` và `RedFlags` là các value object được Python backend tính toán sau khi AI trích xuất xong.
- Gắn 1-1 với `Offer` (composition).

---

### CvFile
File đính kèm của CV (PDF, DOCX). Lưu đường dẫn S3, văn bản đã được OCR/trích xuất (`extracted_text`), và trạng thái xử lý. Một CV có thể có nhiều file (ví dụ: CV chính + portfolio), trong đó một file được đánh dấu là `is_primary`.

---

### WorkExperience
Một vị trí công việc trong lịch sử làm việc của ứng viên. Ngoài thông tin cơ bản, còn có `depth_evaluation` — đánh giá chiều sâu kinh nghiệm do AI tính toán (độ phức tạp kỹ thuật, tác động thực tế, kỹ năng lãnh đạo...).

---

### Education
Thông tin học vấn. `is_tech_major` đánh dấu chuyên ngành kỹ thuật, dùng để tính điểm học vấn trong pipeline đánh giá. `gpa_scale` được Python tự suy ra nếu CV không ghi rõ.

---

### Project
Dự án cá nhân hoặc dự án trong công việc. Tương tự `WorkExperience`, có `depth_evaluation` và `has_public_repo` — dùng để đánh giá mức độ chứng minh được kỹ năng thực tế.

---

### Certificate
Chứng chỉ nghề nghiệp. `credibility_tier` phân loại độ uy tín (ví dụ: global-standard, vendor-specific, online-course) để hệ thống chấm điểm chứng chỉ có trọng số phù hợp.

---

### Skill & CvSkill
`Skill` là danh mục kỹ năng chuẩn hóa toàn hệ thống, có `canonical` để ánh xạ các biến thể tên về một định danh chung (ví dụ: "ReactJS", "React.js", "React" → `react`).

`CvSkill` là bảng liên kết giữa `Cv` và `Skill`, bổ sung `months_of_experience` — số tháng ứng viên sử dụng kỹ năng đó trong thực tế.

---

### Language & CvLanguage
`Language` là danh mục ngôn ngữ. `CvLanguage` liên kết ngôn ngữ với CV, bổ sung `proficiency` (mức độ thành thạo từ BEGINNER đến PROFICIENT) và chứng chỉ ngôn ngữ nếu có.

---

### ProvenSkill
Value object được Python backend tính toán sau khi AI trích xuất xong. Tổng hợp các kỹ năng **có bằng chứng thực tế** (xuất hiện trong `WorkExperience` hoặc `Project`), phân biệt với kỹ năng chỉ được ứng viên tự khai trong mục Skills.

Mỗi `ProvenSkill` lưu: `canonical` (tên chuẩn), `total_months_used` (tổng số tháng sử dụng), `work_exp_count` (số công ty đã dùng), `project_count` (số dự án đã dùng).

---

### RedFlags
Value object tổng hợp các dấu hiệu cảnh báo về hồ sơ, do Python backend phát hiện:
- `job_hopping_detected`: hay nhảy việc (thời gian làm việc trung bình quá ngắn).
- `employment_gaps_months`: tổng số tháng nghỉ việc không có lý do.
- `keyword_stuffing_ratio`: tỉ lệ kỹ năng tự khai không có bằng chứng thực tế — phát hiện ứng viên nhồi từ khóa.

---

## Diagram 4 — Tích Hợp Gmail & AI Embedding

### OAuthState
Lưu trạng thái tạm thời của quy trình OAuth2 PKCE khi kết nối Gmail. Có `expires_at` để tự hết hạn sau một khoảng thời gian ngắn, bảo vệ khỏi CSRF.

### GmailConnection
Thông tin kết nối Gmail của hệ thống: mailbox, access token và refresh token đã được mã hóa. Mỗi `RecruitmentSession` có một email nhận hồ sơ riêng, tương ứng với một `GmailConnection`.

### GmailSyncState
Trạng thái đồng bộ Gmail: `history_id` dùng cho Gmail push notification, các con trỏ phân trang bootstrap, thời điểm poll tiếp theo, số lần thất bại liên tiếp. Dùng để hệ thống tự phục hồi khi mất kết nối.

---

### GmailCvImport
Bản ghi một file CV được nhận qua email. Lưu thông tin email gốc (sender, subject, filename), đường dẫn S3 của file, trạng thái xử lý (`intake_status`), kết quả sàng lọc tự động và kết quả duyệt thủ công của HR.

**Quan hệ nổi bật:**
- Sở hữu `GmailIntakeEvent` ghi lại lịch sử hành động xử lý import (composition).
- Sở hữu `CandidateEmail` là các email phản hồi đã được gửi từ import này.
- Liên kết với `RecruitmentSession` để biết hồ sơ thuộc đợt tuyển dụng nào.

### GmailIntakeEvent
Bản ghi lịch sử một hành động xử lý `GmailCvImport`: HR phê duyệt, từ chối, chuyển phiên... Dùng để audit trail và hiển thị timeline cho HR.

### CandidateEmail
Email gửi đến ứng viên: thư mời phỏng vấn, thư thông báo kết quả, thư xác nhận nhận hồ sơ. Lưu trạng thái gửi (`status`), số lần thử (`attempts`), `gmail_thread_id` để theo dõi luồng hội thoại.

---

### CvEmbedding
Vector embedding của một đoạn nội dung CV, sinh bởi model `BAAI/bge-m3` (1024 chiều). Mỗi CV được chia thành nhiều chunk theo loại (`embedding_type`: SUMMARY, SKILL, WORK_EXPERIENCE, PROJECT, EDUCATION, CERTIFICATE), mỗi chunk có một vector riêng.

Dùng cho **semantic search**: tìm CV phù hợp với JD bằng cách so sánh vector cosine similarity thay vì khớp từ khóa.

### JdEmbedding
Tương tự `CvEmbedding` nhưng cho `JobDescription`. Chunk theo loại (`embedding_type`: DESCRIPTION, SKILLS, REQUIREMENTS). Vector của JD và CV dùng cùng model để đảm bảo không gian vector nhất quán khi tính similarity.

**Quan hệ nổi bật:**
- `CvEmbedding` và `JdEmbedding` đều là composition — embedding mất theo entity gốc.
- `content_hash` dùng để phát hiện khi nội dung thay đổi, cần re-embed.
