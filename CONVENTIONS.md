# Project Conventions — Backend Smart Recruitment

Tài liệu này ghi lại tất cả quy tắc code của dự án.
Mọi thành viên và AI assistant đều phải tuân theo.

---

## 1. Architecture — Domain-Driven Design (DDD)

Dự án theo **Clean Architecture / DDD** với 4 tầng, phụ thuộc chỉ đi từ ngoài vào trong:

```
Presentation → Application → Domain ← Infrastructure
```

| Tầng | Vai trò | Không được |
|---|---|---|
| `domain/` | Entity, enum, interface, constant, exception | Import từ bất kỳ tầng nào khác |
| `application/` | Use case, command, handler | Import từ `infrastructure/`, `presentation/` |
| `infrastructure/` | ORM model, repository impl, admin | Import từ `presentation/` |
| `presentation/` | Router, DTO, endpoint paths | Chứa business logic |

### Quy tắc tầng quan trọng

- **Validation business** (file type, file size, ...) nằm ở `application/` — **không** nằm ở `presentation/`
- **Presentation** chỉ: đọc HTTP input → build command → gọi handler → map error → trả response
- **Constants business** (max file size, allowed extensions) nằm ở `domain/constants.py`
- **Endpoint paths** (URL prefix, path segment) nằm ở `presentation/endpoints.py`
- **Module không import lẫn nhau** — dùng chung thì đưa vào `shared/`

---

## 2. Cấu trúc module

```
src/modules/<module>/
├── domain/
│   ├── entities/           # Mỗi entity = 1 file (hoặc gộp nếu cùng aggregate)
│   ├── enums.py
│   ├── constants.py        # Business constants: MAX_FILE_SIZE, ALLOWED_EXTENSIONS
│   ├── exceptions.py
│   ├── error_codes.py
│   ├── value_objects.py
│   └── interfaces/         # Repository ABC, mỗi aggregate/entity = 1 file
├── application/
│   └── use_cases/          # Mỗi file = 1 use case (Command + Handler)
├── infrastructure/
│   └── persistence/
│       ├── models/
│       │   ├── orm.py          # BaseModel (ActiveRecordBaseModel + MetaData)
│       │   ├── tables/         # Mỗi bảng = 1 file, gộp nếu cùng entity (skill.py chứa SkillModel + CvSkillModel)
│       │   └── __init__.py     # register_model(BaseModel) — BẮT BUỘC có ở đây
│       └── repositories/       # Mỗi repository = 1 file
├── presentation/
│   ├── api/                # Mỗi resource = 1 file router
│   ├── dtos/               # Mỗi entity = 1 file DTO, gộp nếu cùng entity
│   └── endpoints.py        # URL paths: CV_PREFIX, CV_UPLOAD
└── di.py                   # Dishka DI provider
```

---

## 3. Đặt tên

### File / thư mục
- `snake_case` cho tất cả: `cv_file.py`, `work_experience_repository.py`

### Class
| Loại | Pattern | Ví dụ |
|---|---|---|
| Entity | `PascalCase` | `Candidate`, `CvFile`, `WorkExperience` |
| ORM Model | `<Entity>Model` | `CandidateModel`, `CvFileModel` |
| Repository interface | `<Entity>RepositoryABC` | `CvFileRepositoryABC` |
| Repository impl | `SQL<Entity>Repository` | `SQLCvFileRepository` |
| Use case command | `<Action><Entity>Command` | `UploadCvFileCommand` |
| Use case handler | `<Action><Entity>Handler` | `UploadCvFileHandler` |
| Use case result | `<Action><Entity>Result` | `UploadCvFileResult` |
| Request DTO | `<Action><Entity>RequestDTO` | `CreateUserRequestDTO` |
| Response DTO | `<Entity>DTO` | `CvFileDTO`, `CandidateDTO` |
| Detail DTO | `<Entity>DetailDTO` | `CvDetailDTO`, `SkillDetailDTO` |
| Exception | `<Entity><Reason>Error` | `CvNotFoundError` |
| Enum | `PascalCase` | `CvStatus`, `EmploymentType` |
| Constant | `SCREAMING_SNAKE_CASE` | `MAX_CV_FILE_SIZE_BYTES` |

### Biến / function
- `snake_case`: `get_by_id()`, `cv_id`, `is_current`
- Private: tiền tố `_`: `_candidate_repo`, `_apply_update()`

---

## 4. Entity — Builder pattern

Mỗi Entity dùng inner `Builder` class:

```python
class CvFile(Entity):
    cv_id: UUID
    file_name: str = Field(min_length=1, max_length=500)

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._cv_id = None
            self._file_name = None

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def build(self) -> 'CvFile':
            return CvFile.model_validate({'id': self._id, 'cv_id': self._cv_id, ...})
```

- `Entity.Builder` cung cấp sẵn `with_id()` — dùng khi cần set UUID cụ thể (upsert)
- **Tất cả entity đều có `tenant_id: UUID`** — bắt buộc cho multi-tenant

---

## 5. ORM Model

### Base class
Mỗi module định nghĩa `BaseModel` riêng trong `models/orm.py`:

```python
from sqlactive import ActiveRecordBaseModel
from sqlalchemy import MetaData

_naming_convention = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}

class BaseModel(ActiveRecordBaseModel):
    __abstract__ = True
    metadata = MetaData(naming_convention=_naming_convention)
```

### Cột và kiểu dữ liệu
| Domain type | SQLAlchemy type |
|---|---|
| `str` | `String(n)` — luôn có length |
| `text` (description) | `Text` |
| `Decimal` | `Numeric(precision, scale)` |
| `datetime (date field)` | `DateTime(timezone=True)` |
| `bool` | `mapped_column(nullable=False, default=...)` |
| `StrEnum` | `Enum(EnumClass)` |
| `IntEnum` | `Enum(EnumClass)` |
| Enum dùng lại từ module khác | `ENUM(EnumClass, create_type=False)` |

### Timestamp convention
- Domain entity: `float` (Unix timestamp)
- DB column: `DateTime(timezone=True)`
- Convert trong `to_entity()`: `self.col.timestamp()`
- Convert trong `from_entity()`: `datetime.fromtimestamp(entity.val, tz=UTC)`
- `created_at` / `updated_at`: **không khai báo** — `ActiveRecordBaseModel` cung cấp tự động

### FK và Cascade rules
- `cv_id → cvs.id`: `ondelete='CASCADE'` — xóa CV thì xóa hết child
- `skill_id → skills.id`: `ondelete='RESTRICT'` — không cho xóa skill đang được dùng
- `language_id → languages.id`: `ondelete='RESTRICT'`
- `cv_level_id → cv_levels.id`: `ondelete='SET NULL'`
- `candidate_id → candidates.id`: `ondelete='CASCADE'`

### Indexes
- `index=True` trên `tenant_id` — tất cả bảng
- `index=True` trên `cv_id` — tất cả bảng con của CV

### Unique constraints
- Lookup table (Skill, Language): `UniqueConstraint('tenant_id', 'name')`
- Join table (CvSkill, CvLanguage): `UniqueConstraint('cv_id', 'skill_id')`, `UniqueConstraint('cv_id', 'language_id')`

### Relationship
- Bên "1" load children: `lazy='selectin'` (tránh N+1)
- Bên "N" load parent: `lazy='select'` (lazy, chỉ load khi cần)

---

## 6. Repository

### Interface (domain layer)
```python
class CvFileRepositoryABC(RepositoryABC[CvFile]):
    @abstractmethod
    async def all_by_cv(self, cv_id: UUID) -> list[CvFile]: ...
```

- Kế thừa `RepositoryABC[T]` từ `shared/domain/bases/repository.py`
- CRUD cơ bản (`get_by_id`, `all`, `create`, `update`, `delete`, `count`) kế thừa sẵn
- Chỉ thêm method đặc thù domain: `all_by_cv`, `get_by_tenant_and_email`, `get_or_create`

### Implementation (infrastructure layer)
```python
class SQLCvFileRepository(
    SQLActiveRepository[CvFile, CvFileModel], CvFileRepositoryABC
):
    @property
    def model_class(self) -> type[CvFileModel]:
        return CvFileModel

    def _apply_update(self, model: CvFileModel, entity: CvFile) -> None:
        model.file_name = entity.file_name
        # ... map fields
```

- Kế thừa `SQLActiveRepository` từ `shared/infrastructure/persistence/repositories/sqlactive.py`
- **Bắt buộc implement**: `model_class` property và `_apply_update()` method
- `_apply_update()` chỉ mutate model — **không** gọi `save()`
- Với date fields: convert `float → datetime` trong `_apply_update`

---

## 7. Use case

### Cấu trúc file
```python
@dataclass
class UploadCvFileCommand:
    tenant_id: uuid.UUID
    original_filename: str
    file_content: bytes
    upload_dir: str
    max_file_size_bytes: int = MAX_CV_FILE_SIZE_BYTES  # default từ domain constant

@dataclass
class UploadCvFileResult:
    candidate: Candidate
    cv: Cv
    cv_file: CvFile

class UploadCvFileHandler:
    def __init__(self, repo: CvFileRepositoryABC) -> None:
        self._repo = repo

    async def handle(self, command: UploadCvFileCommand) -> Result[UploadCvFileResult, Exception]:
        # validate → create entities → persist → return Ok/Err
```

- Command dùng `@dataclass` (không cần Pydantic validation ở tầng này)
- Handler nhận dependency qua constructor
- Luôn trả `Result[T, Exception]` từ `simple_result`
- Config như `upload_dir`, `max_file_size_bytes` truyền qua Command — không import `settings` trực tiếp

---

## 8. DTO

### Phân tách file
```
presentation/dtos/
├── candidate.py        # CandidateDTO
├── cv_detail.py        # CvDetailDTO (root aggregator)
├── cv_level.py         # CvLevelDTO
├── education.py        # EducationDTO
├── language.py         # LanguageDetailDTO (CvLanguage + Language flattened)
├── project.py          # ProjectDTO
├── skill.py            # SkillDetailDTO (CvSkill + Skill flattened)
├── upload.py           # CvFileDTO, UploadCvFileResponseDTO
├── work_experience.py  # WorkExperienceDTO
└── __init__.py         # re-export tất cả
```

- **1 entity = 1 file** — gộp nếu cùng entity context (join table + lookup table)
- **Join table DTO flattened**: `SkillDetailDTO` gộp `CvSkill + Skill`, `LanguageDetailDTO` gộp `CvLanguage + Language`

### Response DTO pattern
```python
class CvFileDTO(EntityResponseDTO):
    cv_id: str
    file_type: str          # enum → .value

    @classmethod
    def from_entity(cls, entity: CvFile) -> 'CvFileDTO':
        return cls(
            id=str(entity.id),          # UUID → str
            cv_id=str(entity.cv_id),
            file_type=entity.file_type.value,  # enum → str
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
```

- UUID fields serialize về `str`
- Enum fields serialize về `.value` (hoặc `.name` cho IntEnum)
- Date fields giữ nguyên `float` (Unix timestamp) — frontend tự convert

### Serialization
- Hiện tại: `snake_case` (tắt `alias_generator`)
- Khi muốn camelCase: thêm lại vào `ResponseDTO.model_config`:
  ```python
  alias_generator=to_camel,
  serialize_by_alias=True,
  ```

---

## 9. Upload flow

Upload CV file tạo 3 bản ghi theo thứ tự:

```
1. INSERT candidates   (full_name = tên file — placeholder)
2. INSERT cvs          (title = tên file, candidate_id = candidate.id)
3. Generate uuid cho cv_file
4. mkdir uploads/<cv.id>/
5. Write bytes → uploads/<cv.id>/<file_uuid>.ext
6. INSERT cv_files     (cv_id = cv.id, file_path = đường dẫn thực)
7. Response ngay → frontend
--- background (sau này) ---
8. Extract text từ file
9. AI parse thông tin
10. UPDATE candidate, cv với data thực
11. UPDATE cv_file.processing_status = COMPLETED
```

---

## 10. UpsertCvDetail flow

Khi có kết quả từ AI extraction, gọi `UpsertCvDetailHandler`:

| Section | Strategy |
|---|---|
| `candidate`, `cv` | get by id → update nếu tồn tại, create nếu chưa có |
| `work_experiences`, `educations`, `projects`, `certificates` | So sánh ids: update existing, create new, **delete removed** |
| `skills` | `delete_by_cv` → `get_or_create Skill` → `create CvSkill` |
| `languages` | `delete_by_cv` → `get_or_create Language` → `create CvLanguage` |

---

## 11. Migration

```powershell
# Tạo migration sau khi thay đổi ORM model
.venv\Scripts\python.exe -m alembic revision --autogenerate -m "mo_ta"

# Chạy migration
.venv\Scripts\python.exe -m alembic upgrade head

# Rollback 1 bước
.venv\Scripts\python.exe -m alembic downgrade -1

# Xem trạng thái hiện tại
.venv\Scripts\python.exe -m alembic current
```

**Relationship không tạo migration** — chỉ thay đổi schema DB mới cần migrate.

`migrations/env.py` phải import **tất cả** module models và merge metadata:
```python
import modules.users.infrastructure.persistence.models  # noqa: F401
import modules.cv.infrastructure.persistence.models    # noqa: F401

target_metadata = [UsersBaseModel.metadata, CvBaseModel.metadata]
```

---

## 12. DI (Dependency Injection)

Dùng **Dishka** với `Scope.APP` (singleton).

```python
# di.py
cv_file_provider = Provider(scope=Scope.APP)
cv_file_provider.provide(SQLCandidateRepository, provides=CandidateRepositoryABC)
```

Đăng ký vào app trong `main.py`:
```python
app = create_default_app(
    providers=[users_provider, cv_file_provider],
    routers=[users_router, cv_upload_router],
)
```

Router inject dependency qua `FromDishka`:
```python
async def upload_cv_file(
    repo: FromDishka[CvFileRepositoryABC],
) -> DataResponse[CvFileDTO]: ...
```

---

## 13. API Response format

```python
# Single object
return data_response(CvFileDTO.from_entity(entity))
# → {"success": true, "data": {...}}

# Danh sách phân trang
return paginated_response(data=[...], total=100, page=1, page_size=10, skip=0)
# → {"success": true, "data": [...], "pagination": {...}}

# Chỉ message
return message_response('Deleted successfully.')
# → {"success": true, "message": "..."}
```

---

## 14. Multi-tenant

- **Tất cả entity đều có `tenant_id: UUID`** — không có exception
- Duy nhất `CvLevel` không có `tenant_id` vì là lookup table global
- Unique constraint trên lookup table: `(tenant_id, name)` — không phải chỉ `name`
- Query luôn filter theo `tenant_id`

---

## 15. Code style

- Linter/formatter: **ruff** (`ruff.toml` ở root)
- Chạy check: `.venv\Scripts\python.exe -m ruff check src/`
- Auto fix: `.venv\Scripts\python.exe -m ruff check --fix src/`
- Python convention: `snake_case` cho field Python — serialization format là concern riêng của DTO layer
- Tránh `from __future__ import annotations` trong DTO files nếu có circular import issue

---

## 16. Linting rules đã ignore (ruff.toml)

| Rule | Lý do ignore |
|---|---|
| `PLR0913` | Use case handler/upsert cần nhiều repo dependency |
| `PLR0911` | Use case handler có nhiều return path (`Ok`/`Err`) |
| `TC001`, `TC003` | DTO files cần runtime import cho `from_entity()` |
| `BLE001` | Repository catch broad `Exception` là intentional |
| `ANN002/003` | `*args/**kwargs` không cần annotate |
| `D1xx` | Docstring không bắt buộc |
| `E501` | Line length không enforce cứng |
| `FBT001/002` | Boolean param trong domain là chấp nhận được |

---

## 17. Constants — Phân loại và vị trí lưu

Constants được chia làm 2 loại, mỗi loại đặt ở một nơi khác nhau:

### Business constants → `domain/constants.py`

Là giá trị liên quan đến nghiệp vụ — không phụ thuộc vào HTTP hay framework.

```python
# src/modules/cv/domain/constants.py

MAX_CV_FILE_SIZE_MB: int = 10
MAX_CV_FILE_SIZE_BYTES: int = MAX_CV_FILE_SIZE_MB * 1024 * 1024

ALLOWED_CV_EXTENSIONS: frozenset[str] = frozenset({'.pdf', '.doc', '.docx'})

ALLOWED_CV_MIME_TYPES: frozenset[str] = frozenset({
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
})
```

Dùng trong `application/` (use case) và `presentation/` (doc string, summary):
```python
# application/use_cases/upload_cv_file.py
from modules.cv.domain.constants import ALLOWED_CV_EXTENSIONS, MAX_CV_FILE_SIZE_BYTES

# presentation/api/upload.py — chỉ dùng để hiển thị trong doc
from modules.cv.domain.constants import MAX_CV_FILE_SIZE_MB

summary=f'Upload CV (max {MAX_CV_FILE_SIZE_MB} MB)'
```

Constants có thể override qua `settings` (`.env`), nhưng domain constant là **default**:
```python
# Command nhận max_file_size_bytes với default từ domain constant
# Presenter truyền vào từ config nếu muốn override
@dataclass
class UploadCvFileCommand:
    max_file_size_bytes: int = MAX_CV_FILE_SIZE_BYTES  # default từ domain
```

### Endpoint paths → `presentation/endpoints.py`

Là URL string — concern của HTTP layer, không liên quan đến nghiệp vụ.

```python
# src/modules/cv/presentation/endpoints.py

CV_PREFIX: str = '/cvs'
CV_UPLOAD: str = '/upload'
```

Dùng trong router để tránh hardcode string:
```python
# presentation/api/upload.py
from modules.cv.presentation.endpoints import CV_PREFIX, CV_UPLOAD

router = APIRouter(prefix=CV_PREFIX, tags=['cvs'], route_class=DishkaRoute)

@router.post(CV_UPLOAD, ...)
async def upload_cv_file(...): ...
```

### Tóm tắt: "Constant này thuộc về ai?"

| Câu hỏi | Đặt ở |
|---|---|
| "Nếu đổi HTTP framework thì constant này có thay đổi không?" | Nếu **không** → `domain/constants.py` |
| "Constant này có ý nghĩa nghiệp vụ không?" | Nếu **có** → `domain/constants.py` |
| "Đây là URL path, HTTP method, tag?" | → `presentation/endpoints.py` |
| "Dùng chung nhiều module?" | → `shared/domain/constants.py` |

---

## 18. API — Quy tắc định nghĩa endpoint

### Cấu trúc file router

Mỗi resource = 1 file trong `presentation/api/`:

```
presentation/api/
├── __init__.py     ← export tất cả router với alias rõ ràng
├── upload.py       ← router upload CV
└── cv.py           ← router CRUD CV (khi có)
```

`__init__.py` export với tên rõ ràng:
```python
from modules.cv.presentation.api.upload import router as cv_upload_router

__all__ = ['cv_upload_router']
```

Đăng ký vào `main.py`:
```python
from modules.cv.presentation.api import cv_upload_router

app = create_default_app(routers=[users_router, cv_upload_router])
```

### Cấu trúc 1 endpoint

```python
# presentation/api/upload.py
from modules.cv.domain.constants import MAX_CV_FILE_SIZE_MB
from modules.cv.presentation.endpoints import CV_PREFIX, CV_UPLOAD

router = APIRouter(
    prefix=CV_PREFIX,       # từ endpoints.py — không hardcode '/cvs'
    tags=['cvs'],
    route_class=DishkaRoute,
)

@router.post(
    CV_UPLOAD,              # từ endpoints.py — không hardcode '/upload'
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload CV (PDF/DOC/DOCX, max {MAX_CV_FILE_SIZE_MB} MB)',
)
async def upload_cv_file(
    file: UploadFile,
    tenant_id: uuid.UUID,                           # query param
    repo: FromDishka[CvFileRepositoryABC],          # DI inject
) -> DataResponse[UploadCvFileResponseDTO]:
    # 1. Đọc input HTTP
    content = await file.read()

    # 2. Build command
    command = UploadCvFileCommand(
        tenant_id=tenant_id,
        original_filename=file.filename or 'upload',
        file_content=content,
        upload_dir=settings.upload.upload_dir,
        max_file_size_bytes=settings.upload.max_file_size_bytes,
    )

    # 3. Gọi handler
    result = await UploadCvFileHandler(repo).handle(command)

    # 4. Map error → HTTP status
    if not result:
        exc = result.unwrap_error()
        msg = str(exc)
        if 'Unsupported file type' in msg:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=msg)
        if 'exceeds' in msg:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=msg)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=msg)

    # 5. Trả response
    return data_response(UploadCvFileResponseDTO.from_result(result.unwrap_value()))
```

### Quy tắc endpoint

| Rule | Đúng | Sai |
|---|---|---|
| Prefix/path | Dùng constant từ `endpoints.py` | Hardcode `'/cvs'`, `'/upload'` |
| Validation | Nằm trong use case handler | Nằm trong router function |
| Settings | Truyền vào command | Import `settings` trong handler |
| HTTP status | Map từ error message trong router | Return error code từ domain |
| Response | Dùng `data_response()`, `paginated_response()`, `message_response()` | Tự build dict |
| Status code | `status_code=status.HTTP_201_CREATED` cho POST tạo mới | Mặc định 200 cho tất cả |

### HTTP method convention

| Action | Method | Status code | Response |
|---|---|---|---|
| Lấy 1 item | `GET /{id}` | 200 | `DataResponse[DTO]` |
| Lấy danh sách | `GET /` | 200 | `PaginatedResponse[DTO]` |
| Tạo mới | `POST /` | 201 | `DataResponse[DTO]` |
| Upload file | `POST /upload` | 201 | `DataResponse[DTO]` |
| Cập nhật toàn bộ | `PUT /{id}` | 200 | `DataResponse[DTO]` |
| Cập nhật một phần | `PATCH /{id}` | 200 | `DataResponse[DTO]` |
| Xóa | `DELETE /{id}` | 200 | `MessageResponse` |
