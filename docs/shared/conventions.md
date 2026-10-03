# Convention dự án

## 1. Đặt tên

### File và thư mục
- Dùng `snake_case` cho tất cả file và thư mục Python: `create_user.py`, `user_repository.py`
- Tên file phản ánh nội dung chính: `create_user.py` chứa `CreateUserHandler`

### Class
- Dùng `PascalCase`: `UserModel`, `CreateUserHandler`, `UserNotFoundError`
- Entity: `User`, `Job`, `Candidate`
- Use case handler: `CreateUserHandler`, `GetUserHandler`
- Repository interface: `UserRepositoryABC`
- Repository implementation: `SQLiteUserRepository`
- Instrumentation: `CreateUserInstrumentation`
- DTO: `CreateUserRequestDTO`, `UpdateUserRequestDTO`, `UserDTO`
- Exception: `UserNotFoundError`, `ConflictError`
- Enum: `Role`, `Gender`

### Function và biến
- Dùng `snake_case`: `get_by_id()`, `is_active`, `phone_number`
- Private method/attribute: tiền tố `_`: `_user_repository`, `_logger`
- Abstract method: dùng `@abstractmethod` decorator

### Constant
- Dùng `SCREAMING_SNAKE_CASE`: `MAX_RETRIES`, `DEFAULT_ROLE`
- Đặt trong `domain/constants.py` của module hoặc `shared/domain/constants.py` nếu dùng chung

---

## 2. Cấu trúc module

Mỗi module trong `src/modules/<tên_module>/` có cấu trúc:

```
<module>/
├── domain/                 # Logic nghiệp vụ — không phụ thuộc framework
│   ├── entities.py         # Domain entity kế thừa Entity base
│   ├── value_objects.py    # Value object kế thừa ValueObject base
│   ├── enums.py            # Enum của module
│   ├── collections.py      # Collection kế thừa Collection base
│   ├── exceptions.py       # Exception kế thừa Error base
│   ├── error_codes.py      # ErrorCode enum của module
│   └── interfaces/
│       └── repositories.py # Repository interface (ABC)
├── application/
│   └── use_cases/          # Mỗi file = 1 use case
│       ├── create_*.py
│       ├── get_*.py
│       ├── list_*.py
│       ├── update_*.py
│       └── delete_*.py
├── infrastructure/
│   ├── persistence/
│   │   ├── models/
│   │   │   ├── __init__.py     # Gọi register_model() ở đây
│   │   │   └── sqlite.py       # SQLAlchemy model
│   │   ├── repositories/
│   │   │   ├── mock.py         # Mock repository cho test
│   │   │   └── sqlite.py       # SQLAlchemy repository
│   │   └── admin.py            # SQLAdmin view
│   └── instrumentation/
│       └── use_cases.py        # Concrete instrumentation logger
├── presentation/
│   ├── api.py                  # FastAPI router
│   └── dtos.py                 # Request/Response DTOs
└── di.py                       # Dishka DI provider
```

### Quy tắc quan trọng
- Module **không được import lẫn nhau**
- Nếu cần dùng chung thì đưa vào `shared/`
- `domain/` không được import từ `infrastructure/` hay `presentation/`

---

## 3. Use case

Mỗi use case gồm 2 class trong cùng 1 file:

```python
# Command — dữ liệu đầu vào, dùng Pydantic BaseModel
class CreateUserCommand(BaseModel):
    username: str
    email: EmailStr

# Handler — xử lý command, kế thừa CommandHandler[TCommand, TResult]
class CreateUserHandler(CommandHandler[CreateUserCommand, Result[User, Exception]]):
    async def handle(self, command: CreateUserCommand) -> Result[User, Exception]:
        ...
```

- Handler nhận dependency qua constructor (không dùng global)
- Luôn trả `Result[T, Exception]` từ thư viện `simple_result`
- Dùng instrumentation để log: `before()`, `after()`, `error()`, `not_found()`

---

## 4. Repository

### Interface (domain)
```python
class UserRepositoryABC(ABC):
    @abstractmethod
    async def get_by_id(self, id_: UUID) -> User | None: ...

    @abstractmethod
    async def all(self, odata_options: ODataQueryOptions) -> list[User]: ...

    @abstractmethod
    async def create(self, user: User, password: HashedSecretStr) -> User: ...

    @abstractmethod
    async def update(self, user: User, password: HashedSecretStr | None = None) -> User | None: ...

    @abstractmethod
    async def delete(self, id_: UUID) -> None: ...

    @abstractmethod
    async def count(self, odata_options: ODataQueryOptions | None = None) -> int: ...
```

### Implementation (infrastructure)
- Đặt tên theo DB driver: `SQLiteUserRepository`, `PostgresUserRepository`
- Không chứa logic nghiệp vụ — chỉ mapping data

---

## 5. DTO

### Request DTO
- Kế thừa `RequestDTO` (có camelCase alias tự động)
- Đặt tên: `CreateUserRequestDTO`, `UpdateUserRequestDTO`, `PartialUpdateUserRequestDTO`

### Response DTO
- Kế thừa `EntityResponseDTO` nếu là entity (có `id`, `created_at`, `updated_at`)
- Cung cấp classmethod `from_entity(entity) -> DTO`
- Đặt tên: `UserDTO`, `JobDTO`

---

## 6. Response format

### Có data (GET, POST, PUT, PATCH)
```json
{
  "success": true,
  "data": { }
}
```

### Danh sách có phân trang
```json
{
  "success": true,
  "data": [],
  "pagination": {
    "total": 100,
    "page": 1,
    "pageSize": 10,
    "skip": 0
  }
}
```

### Không có data (DELETE)
```json
{
  "success": true,
  "message": "Deleted successfully."
}
```

### Lỗi (RFC 9457)
```json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "User with id ... not found.",
  "code": "NOT_FOUND",
  "instance": "urn:uuid:..."
}
```

---

## 7. Error và Exception

### Định nghĩa error code
```python
# domain/error_codes.py
class UserErrorCode(StrEnum):
    USER_NOT_FOUND = 'USER_NOT_FOUND'
    USERNAME_TAKEN = 'USERNAME_TAKEN'
```

### Định nghĩa exception
```python
# domain/exceptions.py — kế thừa Error từ shared
class UserNotFoundError(Error):
    def __init__(self, id_: UUID) -> None:
        super().__init__(
            status=404,
            title='User Not Found',
            detail=f'User with id {id_} not found.',
            code=UserErrorCode.USER_NOT_FOUND,
        )
```

### Error code chung (shared)
| Code | HTTP | Dùng khi |
|---|---|---|
| `NOT_FOUND` | 404 | Resource không tồn tại |
| `CONFLICT` | 409 | Resource đã tồn tại |
| `VALIDATION_ERROR` | 400 | Dữ liệu đầu vào không hợp lệ |
| `UNPROCESSABLE` | 422 | Không thể xử lý request |
| `AUTHENTICATION_ERROR` | 401 | Chưa xác thực |
| `AUTHORIZATION_ERROR` | 403 | Không có quyền |
| `UNEXPECTED_ERROR` | 500 | Lỗi không mong đợi |

---

## 8. Database và Migration

### Đăng ký model
Mỗi module tự đăng ký SQLAlchemy model trong `models/__init__.py`:

```python
from modules.users.infrastructure.persistence.models.sqlite import BaseModel
from shared.infrastructure.db import register_model

register_model(BaseModel)
```

### Tạo migration
```powershell
# Sau khi thay đổi model
.venv\Scripts\python.exe -m alembic revision --autogenerate -m "mô_tả_thay_đổi"

# Chạy migration
.venv\Scripts\python.exe -m alembic upgrade head
```

### Naming convention constraint
- Unique: `uq_<table>_<column>`
- Foreign key: `fk_<table>_<column>_<ref_table>`
- Index: `ix_<column>`
- Check: `ck_<table>_<constraint_name>`

---

## 9. Dependency Injection

Dùng **Dishka** với scope `APP` (singleton cho toàn bộ app lifecycle).

```python
# di.py
provider = Provider(scope=Scope.APP)
provider.provide(SQLiteUserRepository, provides=UserRepositoryABC)
provider.provide(get_create_user_instrumentation, provides=CreationUseCaseInstrumentation)
```

Đăng ký provider vào app trong `main.py`:
```python
app = create_default_app(
    providers=[users_provider],
    routers=[users_router],
    admin_views=[UserAdmin],
)
```

---

## 10. Logging

- Dùng `structlog` với format JSON
- Lấy logger: `get_app_logger('module.action')`
- Log qua `UseCaseInstrumentation` — không log thẳng trong use case
- Các path bị exclude khỏi access log: `health`, `docs`, `redoc`, `openapi.json`, `admin`

---

## 11. Commit message

Theo Conventional Commits. Xem chi tiết tại [COMMITS.md](../../COMMITS.md).

```
feat(users): add phone number field to user profile
fix(authen): handle expired refresh token correctly
refactor(shared): extract pagination logic to helper
```
