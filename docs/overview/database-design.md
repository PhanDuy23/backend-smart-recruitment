# Thiết kế cơ sở dữ liệu Smart Recruitment

## 1. Phạm vi dữ liệu

Hệ thống dùng dữ liệu chung cho một doanh nghiệp; quyền truy cập được xác định theo vai trò và phân công nghiệp vụ.

## 2. Các bảng hiện có

| Nhóm | Bảng | Nội dung |
| --- | --- | --- |
| Tài khoản | `users` | Tài khoản, thông tin cá nhân và vai trò. |
| Ứng viên và CV | `candidates`, `cvs`, `cv_files`, `cv_levels` | Một ứng viên có nhiều CV; một CV có nhiều file; cấp độ là danh mục dùng chung. Bảng `cvs` lưu metadata CV (title, summary, lương kỳ vọng, …), **`note`** (ghi chú HR, `TEXT`), **`interview_schedule`** (lịch phỏng vấn dạng text, `VARCHAR(2000)`), và **`status`** (`CvStatus`, enum pipeline + vòng đời). |
| Nội dung CV | `work_experiences`, `educations`, `projects`, `certificates` | Các phần nội dung liên kết với CV. |
| Kỹ năng | `skills`, `cv_skills` | Danh mục kỹ năng và liên kết CV–kỹ năng. |
| Ngôn ngữ | `languages`, `cv_languages` | Danh mục ngôn ngữ và liên kết CV–ngôn ngữ. |
| Embedding | `cv_embeddings` | Vector pgvector 1024 chiều, loại embedding, chunk, mô hình và metadata. |
| Lịch rảnh | `user_availability_schedules`, `user_availability_slots` | User tạo nhiều bộ lịch có tên; tùy chọn `recruitment_session_id`; mỗi bộ có nhiều khung (`slot_date`, `start_time`, `end_time`). Xóa bộ → CASCADE xóa khung. API: [availability/api.md](../availability/api.md). |
| Migration | `alembic_version` | Phiên bản schema, không phải bảng nghiệp vụ. |

## 3. Quan hệ và ràng buộc

- Khóa chính dùng UUID; thông tin tạo/cập nhật được lưu theo model.
- `users.username`, `users.email`, `skills.name`, `languages.name`, `cv_levels.name` là duy nhất toàn hệ thống.
- `cvs.candidate_id` liên kết ứng viên; `cvs.cv_level_id` có thể để trống.
- `cvs.summary`: tóm tắt hồ sơ (thường từ extract AI); `cvs.note` và `cvs.interview_schedule`: do HR nhập/sửa qua API, **không** bị ghi đè khi upload/extract lại CV (chỉ cập nhật qua `PATCH …/note`, `PATCH …/interview-schedule`, hoặc gửi trong `PATCH /api/v1/cvs/{id}`). Migration: `note` — `c7e4a91b2d03`; `interview_schedule` — `e8f1a2b3c4d5`. `cvs.status` cập nhật qua `PATCH …/status`. Chi tiết: [partial-update CV](../cv/partial-update.md).
- Nội dung CV, file và embedding liên kết `cvs.id`; xóa CV áp dụng các ràng buộc cascade đã khai báo.
- Cặp `(cv_id, skill_id)`, `(cv_id, language_id)` là duy nhất; danh mục đang được tham chiếu có ràng buộc RESTRICT.
- Embedding duy nhất theo `(cv_id, embedding_type, chunk_index)`; chỉ mục theo `embedding_type` và `cv_id`.
- Kinh nghiệm lưu theo tháng: `cvs.total_months_of_experience`, `cv_skills.months_of_experience`.
- `created_by`/`updated_by` chưa có khóa ngoại tới `users`; các trường này không thay thế phân quyền.

## 4. Phần cần bổ sung cho luồng tuyển dụng đầy đủ

Yêu cầu/JD/tin tuyển dụng, hồ sơ ứng tuyển theo vị trí, lịch và đánh giá phỏng vấn, phê duyệt, Offer, checklist tiếp nhận, Talent Pool, kết nối Gmail và lịch sử thông báo cần được thiết kế bằng migration riêng. Xem [tổng quan đồ án](project-overview.md).

Schema chi tiết được xác định bởi ORM và migration. Migration lịch sử được giữ nguyên để database cũ nâng cấp tuần tự; không sửa lại các revision đã áp dụng.
