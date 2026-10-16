# Upsert CV Detail

## Tổng quan

`UpsertCvDetailHandler` nhận một `CvDetailDTO` — snapshot toàn bộ thông tin CV —
và đồng bộ tất cả các bảng liên quan vào database. Được gọi sau khi:

- AI extraction hoàn tất và có kết quả parse từ file CV
- Người dùng chỉnh sửa thủ công thông tin CV qua giao diện

Use case này **không** expose trực tiếp qua HTTP endpoint hiện tại — được gọi nội bộ
từ AI extraction pipeline hoặc sẽ được expose qua endpoint `PUT /cvs/{id}` trong tương lai.

---

## Input — `UpsertCvDetailCommand`

```python
@dataclass
class UpsertCvDetailCommand:
    cv_detail: CvDetailDTO    # snapshot toàn bộ CV
    updated_by: uuid.UUID | None = None
```

`CvDetailDTO` là object lớn chứa toàn bộ thông tin:

```json
{
  "id": "<cv_id>",
  "tenant_id": "<tenant_id>",
  "title": "Senior Python Developer",
  "summary": "8+ years experience in backend development...",
  "total_months_of_experience": "8.50",
  "expected_salary": "3000.00",
  "currency": "USD",
  "available_from": 1735689600.0,
  "processing_status": "completed",
  "status": "active",
  "candidate": {
    "id": "<candidate_id>",
    "full_name": "Nguyen Van A",
    "email": "nguyenvana@gmail.com",
    "phone_number": "0901234567",
    "address": "Ho Chi Minh City",
    "date_of_birth": 757382400.0,
    "gender": "male",
    "linked_in_url": "https://linkedin.com/in/nguyenvana",
    "github_url": "https://github.com/nguyenvana",
    "portfolio_url": null,
    "created_at": 1728000000.0,
    "updated_at": 1728000000.0
  },
  "cv_level": null,
  "files": [],
  "work_experiences": [
    {
      "id": "<we_id>",
      "company_name": "Tech Corp",
      "position": "Senior Backend Engineer",
      "employment_type": "full_time",
      "location": "Ho Chi Minh City",
      "start_date": 1609459200.0,
      "end_date": null,
      "is_current": true,
      "description": "Lead backend team...",
      "responsibilities": "Design microservices architecture...",
      "achievements": "Reduced API latency by 40%...",
      "created_at": 1728000000.0,
      "updated_at": 1728000000.0
    }
  ],
  "educations": [
    {
      "id": "<edu_id>",
      "institution": "HCMUT",
      "degree": "Bachelor",
      "field_of_study": "Computer Science",
      "start_date": 1346803200.0,
      "end_date": 1472601600.0,
      "gpa": "3.80",
      "description": null,
      "created_at": 1728000000.0,
      "updated_at": 1728000000.0
    }
  ],
  "projects": [ ... ],
  "certificates": [ ... ],
  "skills": [
    {
      "cv_skill_id": "<cv_skill_id>",
      "skill_id": "<skill_id>",
      "skill_type": "TECHNICAL",
      "name": "Python",
      "description": null,
      "months_of_experience": "5.00"
    }
  ],
  "languages": [
    {
      "cv_language_id": "<cv_language_id>",
      "language_id": "<language_id>",
      "name": "English",
      "code": "en",
      "proficiency": "advanced",
      "certificate": "IELTS 7.0"
    }
  ]
}
```

---

## Output — `UpsertCvDetailResult`

```python
@dataclass
class UpsertCvDetailResult:
    candidate: Candidate
    cv: Cv
    work_experiences: list[WorkExperience]
    educations: list[Education]
    projects: list[Project]
    certificates: list[Certificate]
    cv_skills: list[CvSkill]
    cv_languages: list[CvLanguage]
```

---

## Chiến lược upsert từng section

### Candidate và Cv — upsert by id

```
get_by_id(dto.candidate.id)
  ├── tồn tại → update() với data mới
  └── chưa có → create()
```

Đây là trường hợp bình thường sau upload: candidate và cv đã được tạo placeholder,
upsert sẽ điền thông tin thật từ AI extraction.

### WorkExperience, Education, Project, Certificate — upsert list by id

```
incoming_ids = {item.id for item in dto_items}
existing     = repo.all_by_cv(cv_id)
existing_ids = {e.id for e in existing}

# Xóa item đã bị loại khỏi danh sách
for entity in existing:
    if entity.id not in incoming_ids:
        repo.delete(entity.id)

# Create hoặc Update từng item
for item in dto_items:
    if item.id in existing_ids:
        repo.update(entity)   # cập nhật item hiện có
    else:
        repo.create(entity)   # thêm item mới
```

**Item có `id` khớp → update. Item mới (id chưa có trong DB) → create. Item cũ không còn trong payload → delete.**

### Skills và Languages — delete-then-recreate

```
cv_skill_repo.delete_by_cv(cv_id)      # xóa toàn bộ CvSkill của CV này

for skill_dto in dto.skills:
    skill = skill_repo.get_or_create(   # tạo Skill nếu chưa có (lookup table)
        tenant_id, name, skill_type
    )
    cv_skill_repo.create(CvSkill(cv_id, skill.id, months_of_experience))
```

Dùng delete-then-recreate thay vì track từng pair `(cv_id, skill_id)` vì:
- Skill là lookup table — cùng tên skill có thể dùng chung giữa nhiều CV
- `get_or_create` đảm bảo không duplicate Skill trong cùng tenant
- Số lượng skills/languages trong 1 CV nhỏ (< 30) — overhead không đáng kể

---

## Luồng xử lý chi tiết

```
UpsertCvDetailCommand(cv_detail, updated_by)
        │
        ▼
UpsertCvDetailHandler.handle()
        │
        ├─ _upsert_candidate(dto.candidate)
        │       get_by_id → update | create
        │       Trả về: Candidate
        │
        ├─ _upsert_cv(dto, cv_id, tenant_id, candidate.id)
        │       get_by_id → update | create
        │       Trả về: Cv
        │
        ├─ _upsert_list(work_experiences)
        │       all_by_cv → diff → delete removed → update/create each
        │       Trả về: list[WorkExperience]
        │
        ├─ _upsert_list(educations)
        │       Tương tự
        │
        ├─ _upsert_list(projects)
        │       Tương tự
        │
        ├─ _upsert_list(certificates)
        │       Tương tự
        │
        ├─ _upsert_skills(dto.skills)
        │       delete_by_cv → get_or_create Skill → create CvSkill
        │       Trả về: list[CvSkill]
        │
        ├─ _upsert_languages(dto.languages)
        │       delete_by_cv → get_or_create Language → create CvLanguage
        │       Trả về: list[CvLanguage]
        │
        └─ Ok(UpsertCvDetailResult) | Err(Exception)
```

---

## Bảng nào được cập nhật

| Bảng | Chiến lược | Ghi chú |
|---|---|---|
| `candidates` | upsert by id | Cập nhật thông tin cá nhân |
| `cvs` | upsert by id | Cập nhật title, summary, status, processing_status |
| `work_experiences` | upsert list by id | Xóa item bị loại khỏi danh sách |
| `educations` | upsert list by id | Xóa item bị loại khỏi danh sách |
| `projects` | upsert list by id | Xóa item bị loại khỏi danh sách |
| `certificates` | upsert list by id | Xóa item bị loại khỏi danh sách |
| `skills` | get_or_create (shared lookup) | Không xóa — skill dùng chung tenant |
| `cv_skills` | delete_by_cv → recreate | Xóa toàn bộ rồi tạo lại |
| `languages` | get_or_create (shared lookup) | Không xóa — language dùng chung tenant |
| `cv_languages` | delete_by_cv → recreate | Xóa toàn bộ rồi tạo lại |
| `cv_files` | **Không cập nhật** | Quản lý riêng qua upload endpoint |

---

## Lưu ý quan trọng

### Item id trong danh sách

Mỗi item trong `work_experiences`, `educations`, `projects`, `certificates` cần có `id`:
- **Có `id`** và id đã tồn tại trong DB → **update**
- **Có `id`** nhưng id chưa có trong DB → **create** với id đó
- **Không có `id`** (null) → **create** với UUID mới

### Skill và Language là shared lookup table

`Skill` và `Language` có unique constraint trên `(tenant_id, name)`. `get_or_create`
đảm bảo không tạo duplicate trong cùng tenant. Nếu 2 CV cùng tenant đều có skill
"Python", chỉ có 1 bản ghi trong bảng `skills`.

### Không có transaction toàn cục

Mỗi bước là một hoặc nhiều DB operation riêng lẻ. Nếu thất bại ở giữa (ví dụ sau khi
upsert candidate và cv nhưng trước khi upsert work_experiences), các bản ghi đã
được tạo/cập nhật trước đó **không bị rollback**. Khi gọi lại use case với cùng
`cv_detail`, upsert idempotent sẽ đưa DB về trạng thái đúng.

---

## Enum values hợp lệ

### `processing_status`
| Value | Ý nghĩa |
|---|---|
| `pending` | Chờ xử lý |
| `processing` | Đang extract |
| `completed` | Đã extract xong |
| `failed` | Extract thất bại |

### `status`
| Value | Ý nghĩa |
|---|---|
| `draft` | Bản nháp (sau upload) |
| `active` | Đã kích hoạt |
| `archived` | Đã lưu trữ |

### `employment_type`
`full_time` | `part_time` | `contract` | `internship` | `freelance`

### `proficiency`
`beginner` | `elementary` | `intermediate` | `advanced` | `fluent` | `native`

### `gender`
`male` | `female` | `other`

---

## File liên quan

| Loại | Đường dẫn |
|---|---|
| Use case | `src/modules/cv/application/use_cases/upsert_cv_detail.py` |
| Root DTO | `src/modules/cv/presentation/dtos/cv_detail.py` |
| Section DTOs | `src/modules/cv/presentation/dtos/candidate.py` |
| | `src/modules/cv/presentation/dtos/work_experience.py` |
| | `src/modules/cv/presentation/dtos/education.py` |
| | `src/modules/cv/presentation/dtos/project.py` |
| | `src/modules/cv/presentation/dtos/certificate.py` |
| | `src/modules/cv/presentation/dtos/skill.py` |
| | `src/modules/cv/presentation/dtos/language.py` |
| Repository interfaces | `src/modules/cv/domain/interfaces/` (8 file ABCs) |
| Repository impls | `src/modules/cv/infrastructure/persistence/repositories/` |
| DI registration | `src/modules/cv/di.py` |
