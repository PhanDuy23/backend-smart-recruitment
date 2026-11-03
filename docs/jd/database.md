# Bảng JD và phiên tuyển dụng

Model: `src/modules/jobs/models.py`. Migration: `bc43ea02f783_jobs_and_recruitment_sessions.py` (sau `ab32d901e672`). Đây là migration khởi tạo; các thay đổi và hiện trạng mới được ghi bên dưới. Hiện đã có 6 API HM và liên kết phiên với Gmail; chưa tạo application từ JD.

## job_descriptions

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa |
| --- | --- | --- | --- |
| id | UUID | Không | Khóa chính, tự sinh |
| role | VARCHAR(255) | Không | Vị trí tuyển dụng |
| level | VARCHAR(50) | Không | Cấp bậc |
| skills | JSONB | Không | Mảng kỹ năng, ví dụ `["Python", "SQL"]` |
| description | TEXT | Không | Mô tả công việc |
| required_experience | TEXT | Không | Yêu cầu kinh nghiệm |
| status | VARCHAR(30) | Không | DRAFT / PENDING_COMPLETION / COMPLETED / PENDING_HR / PENDING / APPROVED / REJECTED / REQUESTED_CHANGES; mặc định DRAFT |
| reason | TEXT | Có | Lý do cho trạng thái duyệt |
| created_by | UUID | Không | FK users.id: người tạo JD |
| created_at | TIMESTAMPTZ | Không | Mặc định thời điểm tạo |
| updated_at | TIMESTAMPTZ | Không | Mặc định thời điểm tạo; ORM cập nhật khi sửa |

`status` hiện NOT NULL; schema cũ đã được cập nhật qua các migration nêu bên dưới. Check constraint giới hạn giá trị trạng thái và bắt buộc `skills` là mảng JSON. Chưa kiểm tra kiểu từng phần tử kỹ năng ở DB; API HM hiện kiểm tra danh sách chuỗi, số lượng và độ dài từng kỹ năng. Không cho xóa user khi còn được JD tham chiếu.

## recruitment_sessions

> Xem đặc tả chi tiết các endpoint tại: [API Phiên tuyển dụng](../recruitment-sessions/api.md).

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa |
| --- | --- | --- | --- |
| id | UUID | Không | Khóa chính, tự sinh |
| jd_id | UUID | Không | FK job_descriptions.id |
| hiring_manager_id | UUID | Không | FK users.id: Hiring Manager phụ trách |
| department_id | UUID | Có | ID phòng ban, chưa có FK vì hệ thống chưa có bảng phòng ban |
| assigned_hr_id | UUID | Có | FK users.id: HR được phân công |
| sla_due_at | TIMESTAMPTZ | Có | Hạn SLA |
| application_deadline | TIMESTAMPTZ | Có | Hạn nhận hồ sơ |
| status | VARCHAR(10) | Không | OPEN / CLOSED; mặc định OPEN |
| created_at | TIMESTAMPTZ | Không | Mặc định thời điểm tạo |
| updated_at | TIMESTAMPTZ | Không | Mặc định thời điểm tạo; ORM cập nhật khi sửa |

Một JD có thể được dùng cho nhiều phiên tuyển dụng. Không cho xóa JD hoặc Hiring Manager đang được phiên tham chiếu. Khi xóa HR được phân công, `assigned_hr_id` tự chuyển NULL để giữ phiên. Có index trên các cột khóa ngoại để tra cứu.

FK chỉ xác nhận user tồn tại, không xác nhận role. API nghiệp vụ sau này phải kiểm tra đúng role HM/HR, JD đã APPROVED trước khi mở phiên, tự lấy phòng ban từ HM khi có module phòng ban, và kiểm tra hạn nhận hồ sơ. Chưa tự đóng phiên theo deadline. Không bắt buộc duy nhất một phiên OPEN cho một JD.

`updated_at` dùng SQLAlchemy `onupdate=now()`; sửa bằng SQL trực tiếp phải tự cập nhật cột này. Chưa có trigger DB.

## Triển khai DB hiện tại

DB đã được kiểm tra và áp dụng riêng migration tạo hai bảng. Revision đang ghi trong DB là `99104bc01487`, không có trong checkout; giữ nguyên revision này và không `stamp head`. Cần đối chiếu lại lịch sử trước lần Alembic upgrade tiếp theo. Với DB có lịch sử migration đầy đủ, dùng `uv run alembic upgrade head` như bình thường.

Đã kiểm tra upgrade/downgrade, trạng thái, kỹ năng JSON, default, khóa ngoại và quy tắc xóa trên PostgreSQL trong transaction rollback. Không giữ file test hoặc dữ liệu mẫu.

## Cập nhật mở rộng JD đã áp dụng

Migration `ef76bd35ca16` (sau `de65ac24b905`), model vẫn tại `src/modules/jobs/models.py`. Phần này cập nhật các mô tả trạng thái/default cũ phía trên.

### job_descriptions

- `benefits` TEXT NULL: quyền lợi, đãi ngộ.
- `employment_type` VARCHAR(30) NULL: FULL_TIME/PART_TIME/INTERNSHIP/CONTRACT/FREELANCE.
- `work_location` TEXT NULL: địa điểm.
- `work_mode` VARCHAR(20) NULL: ONSITE/HYBRID/REMOTE.
- `min_experience_months` INTEGER NULL: tối thiểu số tháng kinh nghiệm, không âm. Giữ `required_experience` mô tả bằng chữ.
- `status` chuyển NOT NULL, default DRAFT, nhận DRAFT/PENDING/APPROVED/REJECTED/REQUESTED_CHANGES. Giá trị NULL cũ chuyển DRAFT; trạng thái APPROVED/PENDING/REJECTED cũ giữ nguyên.

### recruitment_sessions

- `headcount` INTEGER NOT NULL DEFAULT 1, > 0. Phiên cũ nhận giá trị 1 do chưa có dữ liệu chỉ tiêu thực tế; cần điều chỉnh đúng nhu cầu khi dùng nghiệp vụ thật.
- `salary_min`, `salary_max` NUMERIC(18,2) NULL, không âm, min <= max khi cùng có giá trị.
- `currency` VARCHAR(3) NULL: mã tiền tệ viết hoa dài 3 ký tự, bắt buộc khi nhập ít nhất một đầu lương. Phiên cũ để trống lương/tiền tệ, không tự bịa mức lương.

### jd_approval_events (bảng mới)

- `id` UUID PK, tự sinh.
- `jd_id` UUID NOT NULL FK job_descriptions.id, RESTRICT khi xóa.
- `actor_id` UUID NOT NULL FK users.id, RESTRICT khi xóa.
- `action` VARCHAR(30) NOT NULL: SUBMITTED/APPROVED/REJECTED/REQUESTED_CHANGES.
- `reason` TEXT NULL: ghi chú/lý do.
- `created_at` TIMESTAMPTZ NOT NULL DEFAULT now().

Có index theo jd_id và actor_id. Chưa có API ghi sự kiện hoặc workflow phê duyệt, không tạo lịch sử giả cho các JD cũ.

DB hiện tại đã cập nhật bằng `python scripts/apply_jd_extension_legacy.py` trong transaction, giữ nguyên revision Alembic ngoài checkout. Đã kiểm tra ràng buộc bằng savepoint rollback, giữ nguyên số JD/phiên hiện có. Không chạy `alembic stamp head`. Với DB lịch sử đầy đủ dùng Alembic upgrade thông thường. Không thay đổi FE/API JD trong lần mở rộng schema này.

## Phân biệt chờ HR và chờ HR Manager duyệt — đã áp dụng

Migration: `fa87ce46db27_jd_hr_handoff_status.py`, sau `ef76bd35ca16`. Chỉ sửa CHECK constraint `ck_job_descriptions_jd_status`; không thêm bảng/cột, không đổi kiểu dữ liệu, giữ NOT NULL và default DRAFT.

| Giá trị status | Ý nghĩa |
| --- | --- |
| DRAFT | HM đang soạn JD |
| PENDING_HR | HM đã gửi, HR đang chờ/đang bổ sung thông tin tuyển dụng |
| PENDING | HR đã trình, chờ HR Manager duyệt |
| APPROVED | Được duyệt, cho phép bước đăng tuyển |
| REJECTED | Không được duyệt |
| REQUESTED_CHANGES | Yêu cầu sửa; chi tiết luồng trình lại chưa chốt |

Luồng chính: `DRAFT → PENDING_HR → PENDING → APPROVED`. Trạng thái chỉ thể hiện giai đoạn, không thay cho dữ liệu phân công và kiểm tra quyền trong API. Lịch sử gửi HM→HR và trình HR→HR Manager có thể phân biệt qua trạng thái/đối tượng sự kiện khi API được thiết kế; lần này chưa đổi action của bảng lịch sử hoặc làm API.

DB hiện tại đã áp dụng bằng `python scripts/apply_jd_handoff_legacy.py` trong transaction. Kiểm tra 6 trạng thái hợp lệ và chặn trạng thái không hợp lệ bằng savepoint rollback. Không đổi trạng thái JD cũ; giữ nguyên revision Alembic ngoài checkout, không stamp head. Downgrade sẽ từ chối nếu còn JD PENDING_HR để tránh đẩy nhầm hồ sơ sang hàng chờ duyệt. Các phần trên mô tả migration mở rộng trước đó; bảng status này là quy ước hiện hành.


## Luồng HM → HR Manager hiện hành

Migration `ab98df57ec38_jd_manager_completion.py` thêm giá trị `PENDING_COMPLETION` vào CHECK constraint của `job_descriptions.status`. Đã áp dụng vào DB hiện tại; không thêm bảng/cột, không đổi default DRAFT/NOT NULL, không chuyển trạng thái JD cũ. Giữ revision Alembic ngoài checkout, không stamp head. Script áp dụng riêng: `python scripts/apply_jd_completion_legacy.py`.

Quy ước mới thay luồng cũ có HR trung gian: **DRAFT → PENDING_COMPLETION**. HM gửi cho HR Manager bổ sung thông tin. PENDING_HR/PENDING cùng các trạng thái cũ được giữ để tương thích dữ liệu; API mới không sinh chúng. Trạng thái COMPLETED chưa thêm vì chưa triển khai bước hoàn thiện phía HR Manager.

Khi submit, ghi `jd_approval_events.action = SUBMITTED`, `actor_id` là HM và ghi chú bàn giao HR Manager. Không tạo lịch sử cho thao tác tạo/sửa nháp ở phiên bản này; `created_by`, `created_at`, `updated_at` vẫn theo dõi metadata JD. Không thêm cột liên hệ/cách ứng tuyển trong phạm vi API HM hiện tại.

Downgrade migration từ chối nếu còn JD PENDING_COMPLETION để tránh chuyển nhầm hồ sơ. Chi tiết quyền/trạng thái: [business.md](business.md), hợp đồng request/response: [api.md](api.md).


## Bổ sung dữ liệu HR Manager hoàn thiện JD — đã áp dụng

Migration `bc09ea68fd49_jd_recruitment_completion.py` sau `ab98df57ec38`. **Không tạo bảng mới**, chỉ sửa 2 bảng hiện có:

### job_descriptions

| Thay đổi | Kiểu / Ý nghĩa |
| --- | --- |
| contact_email | VARCHAR(255), NULL: email liên hệ tuyển dụng |
| contact_phone | VARCHAR(30), NULL: số điện thoại liên hệ |
| application_instructions | TEXT, NULL: hướng dẫn/cách ứng tuyển |
| status | Thêm COMPLETED: HR Manager đã xác nhận hoàn thiện |

Ba trường mới cho NULL để HM lưu nháp và giữ tương thích JD cũ; kiểm tra định dạng email/điện thoại và trường bắt buộc khi hoàn thiện sẽ thực hiện trong API HR Manager sau này. Không tự điền dữ liệu liên hệ giả, không tự chuyển JD cũ sang COMPLETED.

### jd_approval_events

Không thêm cột. Mở rộng CHECK của action:

- RECRUITMENT_INFO_UPDATED: HR Manager lưu thông tin bổ sung.
- COMPLETED: HR Manager xác nhận hoàn thiện JD.

Các cột id/jd_id/actor_id/action/reason/created_at giữ nguyên. Người và thời điểm hoàn thiện truy vết từ sự kiện COMPLETED; chưa cần completed_by/completed_at trên JD. Các action cũ giữ nguyên để bảo toàn lịch sử.

Luồng hiện hành dự kiến đầy đủ: `DRAFT → PENDING_COMPLETION → COMPLETED`. COMPLETED chỉ là hoàn thiện nội dung, không đồng nghĩa APPROVED hoặc đã đăng tuyển. Schema hỗ trợ; API HR Manager chưa triển khai và chưa sinh sự kiện mới. DTO trả JD phía HM đã hỗ trợ trạng thái/trường mới, HM không có quyền ghi chúng qua API tạo/sửa.

DB hiện tại đã áp dụng riêng bằng `python scripts/apply_jd_recruitment_completion_legacy.py`. Giữ nguyên revision Alembic ngoài checkout; không stamp. Đã kiểm tra ghi các trường mới, trạng thái COMPLETED, hai action mới và chặn trạng thái/action sai trong savepoint rollback. Downgrade từ chối nếu có dữ liệu trạng thái/sự kiện mới để không xóa nhầm lịch sử.


## API HR Manager đã sử dụng schema

5 API trong [hr-manager-api.md](hr-manager-api.md) đã triển khai; lần này không thêm bảng/cột/migration. Bảng JD lưu 7 trường bổ sung. Bảng jd_approval_events lưu before/after vào reason JSON của RECRUITMENT_INFO_UPDATED; event COMPLETED lưu người và thời điểm hoàn thiện. Các ghi chú API chưa triển khai ở phần lịch sử migration phía trên không còn là hiện trạng mới nhất. FE HR Manager chưa tích hợp.

Liên kết JD–phiên trên FE: không thêm bảng/cột hoặc migration. Tạo phiên khóa JD và kiểm tra OPEN ở service; tóm tắt phiên được đọc từ recruitment_sessions/users hiện có.


## Email nhận CV của phiên — 03/11/2026

Cập nhật bảng `recruitment_sessions`: thêm `application_email VARCHAR(255) NULL UNIQUE`, lưu email `Gmail chung+mã phiên`. Không thêm bảng. Giữ `job_descriptions.contact_email` làm email liên hệ, không phải khóa routing. `intake_code` do BE sinh cho phiên mới và không sửa sau khi phát hành. Đã bổ sung email cho 7 phiên cũ, không đổi mã/các CV. Migration `ce12ad34bf56`, script `scripts/apply_session_application_email.py` hỗ trợ DB legacy và backfill; xem [chi tiết API, dữ liệu và vận hành](../recruitment-sessions/application-email.md).
