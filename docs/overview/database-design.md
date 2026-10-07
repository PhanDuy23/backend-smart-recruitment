# Thiết kế cơ sở dữ liệu Smart CV Search Engine

## 1. Các nhóm dữ liệu

Sơ đồ DBML gồm **15 bảng**, chia thành bốn nhóm:

| Nhóm | Bảng | Nội dung |
| --- | --- | --- |
| Tổ chức và người dùng | `tenant`, `user`, `userTenant` | Đơn vị tuyển dụng, tài khoản và vai trò của người dùng trong từng đơn vị. |
| Ứng viên và CV | `candidate`, `cv`, `cvLevel` | Hồ sơ ứng viên, CV, tệp gốc và cấp độ CV. |
| Nội dung CV | `skill`, `cvSkill`, `project`, `education`, `workExperience`, `certificate`, `language`, `cvLanguage` | Các thông tin có cấu trúc được ghi nhận từ CV. |
| Xử lý AI | `cvProcessing` | Lịch sử tác vụ xử lý CV, trạng thái, kết quả và lỗi. |

## 2. Từ điển dữ liệu

Mỗi bảng dùng khóa chính `uuid`. Các cột `createdAt`, `updatedAt` là thời điểm tạo/cập nhật; một số bảng có thêm `createdBy`, `updatedBy` để ghi người thao tác. Bảng dưới đây tập trung vào các trường nghiệp vụ; kiểu dữ liệu và độ dài chi tiết được xác định trong code DBML gốc.

| Bảng | Khóa và trường chính | Ý nghĩa |
| --- | --- | --- |
| `tenant` | `tenantId` (PK), `name` | Đơn vị tuyển dụng. |
| `user` | `userId` (PK), `email` (unique), `fullName` | Người dùng hệ thống. |
| `userTenant` | `userTenantId` (PK), `userId` (FK), `tenantId` (FK), `role` | Liên kết người dùng với đơn vị và vai trò tại đơn vị đó. Cặp `(userId, tenantId)` là duy nhất. |
| `candidate` | `candidateId` (PK), `tenantId` (FK), `fullName`, `email`, `phoneNumber`, thông tin cá nhân và liên kết hồ sơ | Ứng viên thuộc một đơn vị. Có chỉ mục `(tenantId, email)` và `(tenantId, phoneNumber)`, không phải unique. |
| `cvLevel` | `cvLevelId` (PK), `name` (unique), `description` | Danh mục cấp độ CV. |
| `cv` | `cvId` (PK), `tenantId` (FK), `candidateId` (FK), `cvLevelId` (FK, tùy chọn), `title`, `summary`, kinh nghiệm, lương, thông tin tệp, `extractedText`, `processingStatus`, `status` | Hồ sơ CV và thông tin tệp gốc. Có chỉ mục theo tenant kết hợp ứng viên, trạng thái hoặc cấp độ. |
| `skill` | `skillId` (PK), `name` (unique), `skillType`, `description` | Danh mục kỹ năng. |
| `cvSkill` | `cvSkillId` (PK), `cvId` (FK), `skillId` (FK), `yearsOfExperience` | Kỹ năng trong CV. Cặp `(cvId, skillId)` là duy nhất. |
| `project` | `projectId` (PK), `cvId` (FK), `name`, vai trò, thời gian, trách nhiệm, thành tựu và liên kết | Dự án trong CV. |
| `education` | `educationId` (PK), `cvId` (FK), `institution`, bằng cấp, chuyên ngành, thời gian, GPA | Học vấn trong CV. |
| `workExperience` | `workExperienceId` (PK), `cvId` (FK), `companyName`, `position`, thời gian, `isCurrent`, trách nhiệm và thành tựu | Kinh nghiệm làm việc trong CV. |
| `certificate` | `certificateId` (PK), `cvId` (FK), `name`, đơn vị cấp, thời hạn và thông tin xác minh | Chứng chỉ trong CV. |
| `language` | `languageId` (PK), `name` (unique), `code` | Danh mục ngôn ngữ. |
| `cvLanguage` | `cvLanguageId` (PK), `cvId` (FK), `languageId` (FK), `proficiency`, `certificate` | Ngoại ngữ trong CV. Cặp `(cvId, languageId)` là duy nhất. |
| `cvProcessing` | `cvProcessingId` (PK), `cvId` (FK), `processingType`, `status`, `model`, `prompt`, `resultJson` (`jsonb`), `errorMessage`, thời điểm bắt đầu/kết thúc | Lưu từng lần xử lý CV bằng AI. |

## 3. Quan hệ và ràng buộc quan trọng

| Quan hệ | Mô tả |
| --- | --- |
| `user` ↔ `tenant` qua `userTenant` | Nhiều–nhiều; vai trò được xác định theo từng đơn vị. |
| `tenant` → `candidate`, `cv` | Một–nhiều; mỗi ứng viên và CV gắn với một đơn vị. |
| `candidate` → `cv` | Một–nhiều; một ứng viên có thể có nhiều CV. |
| `cvLevel` → `cv` | Một–nhiều; CV có thể chưa được gán cấp độ. |
| `cv` ↔ `skill` qua `cvSkill` | Nhiều–nhiều; một kỹ năng xuất hiện tối đa một lần trong mỗi CV. |
| `cv` ↔ `language` qua `cvLanguage` | Nhiều–nhiều; một ngôn ngữ xuất hiện tối đa một lần trong mỗi CV. |
| `cv` → `project`, `education`, `workExperience`, `certificate`, `cvProcessing` | Một–nhiều; CV chứa nhiều mục nội dung và có thể được xử lý nhiều lần. |

**Lưu ý về tính nhất quán:** DBML khai báo cả `cv.tenantId` và `cv.candidateId`, nhưng chưa có ràng buộc bảo đảm tenant của CV trùng tenant của ứng viên. Các cột `createdBy`, `updatedBy` cũng chưa được khai báo FK. Thiết kế hiện chưa có bảng shortlist, lịch sử tìm kiếm hoặc nơi lưu vector embedding; các phần này thuộc phạm vi mục tiêu của [tổng quan đồ án](project-overview.md).
