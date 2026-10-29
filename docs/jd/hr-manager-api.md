# API HR Manager — nhận và hoàn thiện JD

Prefix `/api/v1/hr-manager/jds`, Bearer JWT với role `hr_manager`. Admin/HM/HR/Interviewer không có quyền dùng các API này. HR Manager xem chung JD trong doanh nghiệp, chưa phân công riêng theo HR Manager.

| Method | Endpoint | Chức năng |
| --- | --- | --- |
| GET | /api/v1/hr-manager/jds | Danh sách JD HM đã gửi |
| GET | /api/v1/hr-manager/jds/{id} | Chi tiết JD |
| PATCH | /api/v1/hr-manager/jds/{id}/recruitment-info | Lưu thông tin bổ sung |
| POST | /api/v1/hr-manager/jds/{id}/complete | Xác nhận hoàn thiện |
| GET | /api/v1/hr-manager/jds/{id}/history | Lịch sử xử lý |

## Danh sách và chi tiết

Danh sách nhận page >= 1, page_size 1–100 (default 20), status PENDING_COMPLETION/COMPLETED (bỏ trống xem cả hai), search tối đa 200 ký tự, tìm literal trong vị trí/mô tả. Thứ tự updated_at giảm dần + id. Response `{ "success": true, "data": { "items": [...], "total": 1, "page": 1, "page_size": 20 } }`.

Chi tiết trả `{ "success": true, "data": { ...JD... } }`, gồm chuyên môn và thông tin bổ sung. JD nháp/trạng thái legacy hoặc không tồn tại trả 404 ở cả detail/history/PATCH/complete. UUID sai định dạng trả 422.

## Lưu thông tin bổ sung

```json
{
  "benefits": "Bảo hiểm, nghỉ phép và đào tạo theo chính sách công ty.",
  "employment_type": "FULL_TIME",
  "work_mode": "HYBRID",
  "work_location": "TP. Hồ Chí Minh",
  "contact_email": "recruitment@example.com",
  "contact_phone": "+84 901 234 567",
  "application_instructions": "Gửi CV qua email, ghi tên vị trí trong tiêu đề."
}
```

- Chỉ ghi 7 trường trên, không sửa chuyên môn HM, created_by hoặc status. Trường ngoài whitelist/body rỗng trả 422.
- Chỉ sửa khi PENDING_COMPLETION. Lưu từng phần giữ nguyên trạng thái; NULL/chuỗi rỗng xóa giá trị bổ sung để tiếp tục soạn.
- benefits tối đa 20000 ký tự, địa điểm 2000, hướng dẫn 10000, email 255 và đúng định dạng. Điện thoại tối đa 30 ký tự, có 7–15 chữ số, cho phép + đầu chuỗi, khoảng trắng, (), dấu chấm/gạch ngang.
- employment_type: FULL_TIME/PART_TIME/INTERNSHIP/CONTRACT/FREELANCE. work_mode: ONSITE/HYBRID/REMOTE.
- Khóa JD và lưu thông tin/audit trong cùng transaction. Chỉ đổi updated_at và ghi RECRUITMENT_INFO_UPDATED nếu có thay đổi thực tế; gửi lại y nguyên không thêm lịch sử.
- reason của event cập nhật lưu JSON `{ "changes": { "field": { "before": null, "after": "value" } } }`. History trả thêm changes đã parse.

## Xác nhận hoàn thiện

POST không cần body, kiểm tra dữ liệu đã lưu. Bắt buộc chuyên môn HM đầy đủ, benefits, employment_type, work_mode, contact_email, application_instructions. Địa điểm bắt buộc với ONSITE/HYBRID, tùy chọn với REMOTE. Điện thoại tùy chọn, nếu có phải hợp lệ. Thiếu/sai dữ liệu trả 422, giữ trạng thái cũ.

Đủ thông tin: PENDING_COMPLETION → COMPLETED, ghi một event COMPLETED với người/thời điểm; khóa chỉnh sửa. Gọi complete lặp khi COMPLETED trả JD hiện tại, không thêm event. PATCH sau hoàn thiện trả 409. COMPLETED không có nghĩa đã phê duyệt, đăng tuyển hay mở phiên.

## Lịch sử

Nhận page/page_size như danh sách. Response items/total/page/page_size. Mỗi item: id, jd_id, actor_id, actor_name, action, reason, changes, created_at; sắp thời gian giảm dần và id. Gồm sự kiện HM gửi, các lần bổ sung thật và hoàn thiện. Không sửa/xóa lịch sử.

## Code và kiểm thử

Router/service: `src/modules/jobs/hr_manager_api.py`, `hr_manager_service.py`; DTO `dtos.py`; đã đăng ký provider/router vào app. Không đổi DB hoặc FE trong lần này.

19 test API tạm + 25 test hiện có: **44 passed**. Kiểm tra quyền 5 endpoint, ẩn nháp, whitelist, dữ liệu sai/rỗng, lưu từng phần, onsite/remote, complete lặp, khóa sửa, audit before/after, tìm/lọc/phân trang. PostgreSQL thật đã kiểm tra luồng xuyên suốt với rollback. File test tạm xóa theo yêu cầu, không giữ dữ liệu thử.
