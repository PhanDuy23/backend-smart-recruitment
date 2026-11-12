# API JD — Hiring Manager

Prefix `/api/v1/hiring-manager/jds`. Bắt buộc Bearer JWT của tài khoản role `hiring_manager`. Admin/HR/HR Manager/Interviewer không có quyền gọi các API HM này. Tài khoản phải tồn tại, hoạt động theo cơ chế auth chung.

| Method | Path | Chức năng |
| --- | --- | --- |
| POST | /api/v1/hiring-manager/jds | Tạo nháp; 201 |
| GET | /api/v1/hiring-manager/jds | Danh sách JD của HM đang đăng nhập |
| GET | /api/v1/hiring-manager/jds/{id} | Chi tiết JD của mình |
| PATCH | /api/v1/hiring-manager/jds/{id} | Sửa nháp |
| POST | /api/v1/hiring-manager/jds/{id}/submit | Gửi HR Manager bổ sung |
| DELETE | /api/v1/hiring-manager/jds/{id} | Xóa bản nháp của mình, chưa có dữ liệu liên quan |

## Tạo nháp

Tối thiểu `{ "role": "Backend Developer" }`. Ví dụ đầy đủ:

```json
{
  "role": "Backend Developer",
  "level": "Middle",
  "skills": ["Python", "FastAPI", "PostgreSQL"],
  "description": "Phát triển API và tối ưu truy vấn dữ liệu.",
  "required_experience": "Tối thiểu 2 năm kinh nghiệm backend.",
  "min_experience_months": 24
}
```

Trả `{ "success": true, "data": { ...JD... } }`. Người tạo tự lấy từ tài khoản đăng nhập, status DRAFT. Không nhận trường ngoài whitelist. Skills trim, bỏ trùng, không nhận kỹ năng rỗng. Role trim, không rỗng; tối đa 255 ký tự, level 50, description 20000, required_experience 10000, tối đa 100 skill, mỗi skill 100 ký tự.

## Danh sách và chi tiết

Query danh sách: `page` >= 1, `page_size` 1–100 (mặc định 20), `status` tùy chọn, `search` tối đa 200 ký tự. Tìm chuỗi con literal trong vị trí/mô tả; có phân trang và thứ tự ổn định. Quyền sở hữu luôn lọc ở BE trước khi đếm/phân trang.

Response danh sách: `{ "success": true, "data": { "items": [...], "total": 3, "page": 1, "page_size": 20 } }`.

UUID sai định dạng trả 422. JD không có/không thuộc HM trả 404.

## Sửa nháp

Body gồm một hoặc nhiều trường trong body tạo JD. Chỉ cập nhật trường được gửi. Không cho NULL các trường nội dung; `min_experience_months` có thể NULL để xóa yêu cầu số tháng. Body rỗng hoặc trường lạ trả 422. JD không còn DRAFT trả 409.

## Gửi HR Manager

Không cần body. Bắt buộc role/level/description/required_experience có nội dung và skills không rỗng; thiếu trả 422, giữ DRAFT. Đủ thông tin thì status PENDING_COMPLETION và thêm một sự kiện SUBMITTED. Đây là bàn giao, không phải phê duyệt. Gửi lặp ở PENDING_COMPLETION không thêm sự kiện; các trạng thái ngoài DRAFT/PENDING_COMPLETION trả 409.

## Kiểm thử đã thực hiện

20 test API tạm: happy path, sửa nháp, submit thiếu thông tin, ownership, quyền role/anonymous, pagination/search, whitelist chống sửa status/created_by, NULL/blank/giới hạn dữ liệu, submit lặp và khóa chỉnh sửa. Chạy cùng 25 test có sẵn: **45 passed**. Kiểm tra PostgreSQL thật với create/update/list/submit/lịch sử, rollback toàn bộ JD thử. File test tạm được xóa theo yêu cầu; test có sẵn giữ nguyên.

## Xóa bản nháp

`DELETE /api/v1/hiring-manager/jds/{id}` — chỉ HIRING_MANAGER, chỉ JD của mình ở DRAFT. Khóa JD trong transaction; chặn nếu có recruitment_sessions hoặc jd_approval_events tham chiếu. Không cascade xóa lịch sử/phiên. FK conflict đồng thời trả 409. Thành công 200 `{ "success": true, "message": "Đã xóa bản nháp JD." }`; không có/không thuộc mình trả 404, sai role 403, chưa đăng nhập 401, đã gửi/có dữ liệu liên quan 409. Đây là xóa vật lý bản nháp, không thêm cột soft-delete.

Đã kiểm tra 9 trường hợp API/PostgreSQL trong transaction rollback; không giữ dữ liệu thử hoặc file test mới. Tổng số API HM JD hiện là 6.

