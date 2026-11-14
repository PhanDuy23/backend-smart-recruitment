# Cập nhật một phần hồ sơ ứng viên và CV

Base URL: `/api/v1`. Yêu cầu JWT và quyền xem phiên tuyển dụng (`require_session_viewer`: HR, HR Manager, Hiring Manager).

Cơ chế: chỉ các trường có trong body mới được áp dụng (`model_fields_set` / `exclude_unset`). Gửi `null` trên trường optional để **xóa** giá trị; không gửi key thì **giữ nguyên**.

## PATCH /api/v1/candidates/{id}

Cập nhật thông tin liên hệ ứng viên (bảng `candidates`).

**Body:** `full_name`, `email`, `phone_number`, `address`, `date_of_birth`, `gender`, `linked_in_url`, `github_url`, `portfolio_url` — quy tắc như trước (`full_name` không `null`; email/phone trùng → `409`).

**Response `200`:** `CandidateDTO`.

## PATCH /api/v1/cvs/{id}

Cập nhật **toàn bộ hồ sơ CV** có thể chỉnh qua một request: metadata CV, ứng viên (nested), và các section con.

### Trường gốc CV

| Trường | Ghi chú |
| --- | --- |
| `title` | Không nhận `null`. |
| `summary`, `note`, `interview_schedule`, `total_months_of_experience`, `expected_salary`, `currency`, `available_from`, `cv_level_id` | `null` để xóa (số ≥ 0 nếu gửi). `note` tối đa 200 000 ký tự; `interview_schedule` (lịch phỏng vấn) tối đa 2 000 ký tự. |

## PATCH /api/v1/cvs/{id}/interview-schedule

Cập nhật **chỉ** lịch phỏng vấn (cột `cvs.interview_schedule`, tối đa 2 000 ký tự).

```json
{ "interview_schedule": "Thứ Ba 15/11, 14:00 — phòng họp A / Google Meet" }
```

Gửi `{ "interview_schedule": null }` để xóa.

**Response `200`:** `{ "id", "interview_schedule", "updated_at" }` (`CvInterviewScheduleDTO`).

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV không tồn tại |
| 422 | Thiếu key `interview_schedule` hoặc vượt 2 000 ký tự |

## PATCH /api/v1/cvs/{id}/status

Cập nhật **chỉ** trạng thái hồ sơ CV (`cvs.status`).

| Giá trị | Ý nghĩa |
| --- | --- |
| `draft`, `active`, `archived` | Vòng đời hồ sơ |
| `cv_passed` | Đạt vòng sàng lọc CV |
| `cv_failed` | Trượt vòng CV |
| `interview_passed` | Đạt vòng phỏng vấn |
| `interview_failed` | Trượt vòng phỏng vấn |

```json
{ "status": "active" }
```

**Response `200`:** `{ "id", "status", "updated_at" }` (`CvStatusDTO`).

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV không tồn tại |
| 422 | `status` không hợp lệ |

## PATCH /api/v1/cvs/{id}/note

Cập nhật **chỉ** ghi chú nội bộ HR (cột `cvs.note`, kiểu `TEXT`).

```json
{ "note": "Ứng viên phù hợp JD, hẹn PV tuần sau." }
```

Gửi `{ "note": null }` để xóa ghi chú.

**Response `200`:** `{ "id", "note", "updated_at" }` (`CvNoteDTO`).

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV không tồn tại |
| 422 | Thiếu key `note` hoặc vượt 200 000 ký tự |

### Ứng viên nested

```json
{
  "candidate": {
    "phone_number": "0909123456",
    "github_url": null
  }
}
```

Chỉ các field trong `candidate` được áp dụng; không đổi ứng viên khác (anchor theo `candidate_id` của CV).

### Các section danh sách

Gửi **cả danh sách** cho section cần đồng bộ. Danh sách trong request là **trạng thái mới** của section đó:

- Bản ghi có `id` trùng → cập nhật.
- Không có `id` → tạo mới.
- Bản ghi cũ không còn trong mảng → **xóa**.

| Key | Mô tả |
| --- | --- |
| `work_experiences` | Công ty, vị trí, mô tả, thành tích, … |
| `educations` | Trường, bằng, GPA, … |
| `projects` | Tên dự án, mô tả, role, link, … |
| `certificates` | Chứng chỉ, tổ chức cấp, hạn, … |
| `skills` | `name`, `skill_type` (`TECHNICAL` / `SOFT`), `months_of_experience` |
| `languages` | `name`, `code`, `proficiency`, `certificate` |

**Không gửi** key (ví dụ bỏ qua `projects`) → giữ nguyên section đó. Gửi `[]` → xóa hết mục trong section.

**Không** chỉnh `files` (upload file qua API upload), `processing_status`, `status`, `recruitment_session_id`, `jd_match` qua PATCH này.

### Ví dụ

```json
{
  "summary": "8 years backend",
  "candidate": { "address": "Ha Noi" },
  "projects": [
    {
      "name": "Smart Recruitment",
      "description": "ATS",
      "role": "Backend"
    }
  ],
  "skills": [
    { "name": "Python", "skill_type": "TECHNICAL", "months_of_experience": 48 }
  ]
}
```

**Response `200`:** `CvDetailDTO` đầy đủ (candidate, files, work_experiences, educations, projects, certificates, skills, languages, …).

## Mã lỗi

| HTTP | Ý nghĩa |
| --- | --- |
| 404 | CV / ứng viên không tồn tại |
| 409 | Email hoặc SĐT trùng ứng viên khác |
| 422 | Body rỗng, `title`/`full_name: null`, schema không hợp lệ |

## Code

- DTO: `src/modules/cv/presentation/dtos/partial_update.py`
- Merge + load: `cv_detail_merge.py`, `cv_detail_loader.py`
- Handler: `partial_update_cv.py` → `UpsertCvDetailHandler` với `anchor_candidate_id`
