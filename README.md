# Backend - Hệ thống Tuyển dụng Thông minh

Backend API cho hệ thống tuyển dụng thông minh, xây dựng trên nền FastAPI theo kiến trúc Clean Architecture.

## ⚡ Khởi động nhanh

### Yêu cầu cài đặt

| Công cụ | Phiên bản | Tải về |
|---|---|---|
| Python | 3.13+ | https://www.python.org/downloads/ |
| uv | mới nhất | `pip install uv` |
| PostgreSQL | 17 | https://www.postgresql.org/download/ |

### Các bước cài đặt

**1. Clone và vào thư mục project:**
```powershell
git clone <repo-url>
cd backend-smart-recruitment
```

**2. Cài đặt toàn bộ thư viện Python:**
```powershell
uv sync
```

**3. Tạo file cấu hình:**
```powershell
Copy-Item .env.example .env
```

**4. Tạo database trong PostgreSQL:**
```sql
CREATE DATABASE smart_recruitment;
```

**5. Cập nhật chuỗi kết nối DB trong `.env`:**
```
DATABASE__URL=postgresql+asyncpg://<user>:<password>@localhost:5432/smart_recruitment
```

**6. Chạy server:**
```powershell
uv run src/main.py
```

Server khởi động tại `http://localhost:8000`. Bảng DB được tạo tự động, không cần migration thủ công.

**Kiểm tra server và kết nối DB:**
```
GET http://localhost:8000/api/v1/health/
```

## 🏗️ Kiến trúc

Dự án tuân theo mô hình **Clean Architecture**, gồm các tầng:

- **Domain Layer**: Logic nghiệp vụ cốt lõi và các entity.
- **Application Layer**: Use case và application service.
- **Infrastructure Layer**: Tích hợp với các hệ thống bên ngoài (DB, AI...).

Cấu trúc được tổ chức theo **module** (vertical slice), mỗi module có đầy đủ các tầng riêng.

Các pattern và practice đang áp dụng:

- **Builder Pattern** — tạo entity an toàn.
- **Inversion of Control (IoC)** — quản lý dependency qua Dishka.
- **Data Transfer Objects (DTOs)** — cho request và response.
- **Value Objects** — validation dữ liệu.
- **Result Pattern** — xử lý kết quả thao tác.
- **Repository Pattern** — truy cập dữ liệu.
- **OData V4 Query** — filter và sort dữ liệu.
- **Correlation ID** — trace request.

## 🚀 Công nghệ sử dụng

- **FastAPI** — Web framework.
- **PostgreSQL** — Cơ sở dữ liệu chính (async qua asyncpg).
- **SQLActive** — ActiveRecord pattern cho thao tác DB.
- **SQLAdmin** — Giao diện quản trị DB.
- **Dishka** — IoC container.
- **Pydantic** — Validation dữ liệu và quản lý config.
- **Structlog** — Structured logging (JSON).
- **OData V4 Query** — Phân tích OData query.
- **ASGI Correlation ID** — Correlation ID cho mỗi request.
- **Ruff** — Linter và code formatter.
- **Pytest** — Testing framework.

## 📁 Cấu trúc dự án

```
.
├── src/
│   ├── core/                           # Cấu hình và khởi tạo ứng dụng
│   │   ├── middlewares/                # Middleware (logging, rate limit, security headers)
│   │   ├── app.py                      # Factory và setup FastAPI app
│   │   ├── config.py                   # Đọc và validate cấu hình từ biến môi trường
│   │   ├── exception_handlers.py       # Xử lý exception toàn cục
│   │   ├── health.py                   # Theo dõi trạng thái sức khỏe ứng dụng
│   │   └── logger.py                   # Cấu hình structured logging
│   │
│   ├── modules/                        # Các module nghiệp vụ (vertical slice)
│   │   │                               # Module KHÔNG được import lẫn nhau.
│   │   │                               # Nếu cần dùng chung, đưa vào shared/.
│   │   │
│   │   ├── identity/                   # Quản lý danh tính và xác thực
│   │   │   ├── users/                  # Tài khoản người dùng (email, password, role)
│   │   │   └── authen/                 # Xác thực (login, JWT, refresh token)
│   │   │
│   │   ├── tenant/                     # Quản lý nhà tuyển dụng / công ty
│   │   │   └── ...
│   │   │
│   │   ├── cv/                         # Quản lý CV ứng viên — chia 3 sub-module
│   │   │   │
│   │   │   ├── profile/                # "CV này của ai và thông tin tổng quan?"
│   │   │   │   │                       # Tables: candidate, cv, cvLevel
│   │   │   │   ├── domain/
│   │   │   │   ├── application/
│   │   │   │   ├── infrastructure/
│   │   │   │   └── presentation/
│   │   │   │
│   │   │   ├── content/                # "Nội dung bên trong CV là gì?"
│   │   │   │   │                       # Tables: skill, cvSkill, project, education,
│   │   │   │   │                       #         workExperience, certificate,
│   │   │   │   │                       #         language, cvLanguage
│   │   │   │   ├── domain/
│   │   │   │   ├── application/
│   │   │   │   ├── infrastructure/
│   │   │   │   └── presentation/
│   │   │   │
│   │   │   └── processing/             # "Hệ thống đã xử lý CV này như thế nào?"
│   │   │       │                       # Tables: cvProcessing
│   │   │       ├── domain/
│   │   │       ├── application/
│   │   │       ├── infrastructure/
│   │   │       └── presentation/
│   │   │
│   │   ├── search/                     # Tìm kiếm ứng viên / job
│   │   │   │                           # Full-text search, vector similarity search
│   │   │   ├── domain/
│   │   │   ├── application/
│   │   │   ├── infrastructure/         # Tích hợp PostgreSQL FTS hoặc vector DB
│   │   │   └── presentation/
│   │   │
│   │   └── ai/                         # Xử lý AI
│   │       │                           # Extract thông tin từ CV, tạo embedding,
│   │       │                           # matching CV với job description
│   │       ├── extract/                # Trích xuất thông tin từ file CV (PDF, DOCX)
│   │       │   ├── domain/
│   │       │   ├── application/
│   │       │   ├── infrastructure/     # Tích hợp LLM API
│   │       │   └── presentation/
│   │       │
│   │       └── embedding/              # Tạo vector embedding cho CV và job
│   │           ├── domain/
│   │           ├── application/
│   │           ├── infrastructure/     # Tích hợp embedding model
│   │           └── presentation/
│   │
│   ├── shared/                         # Code dùng chung giữa các module.
│   │   │                               # Chỉ chứa abstraction và utility thuần túy,
│   │   │                               # KHÔNG chứa logic nghiệp vụ cụ thể.
│   │   │
│   │   ├── domain/
│   │   │   ├── bases/
│   │   │   │   ├── entity.py           # Base class cho tất cả Entity
│   │   │   │   ├── value_object.py     # Base class cho tất cả Value Object
│   │   │   │   ├── collection.py       # Base class cho Collection (filter/sort)
│   │   │   │   └── error.py            # Base class cho Error
│   │   │   ├── exceptions.py           # Exception gốc toàn hệ thống
│   │   │   └── error_codes.py          # Mã lỗi dùng chung
│   │   │
│   │   ├── application/
│   │   │   ├── instrumentation.py      # Base instrumentation (logging use case)
│   │   │   └── interfaces/
│   │   │       └── command_handler.py  # Interface CommandHandler[TCommand, TResult]
│   │   │
│   │   ├── infrastructure/
│   │   │   └── db.py                   # Khởi tạo DB + auto registry model
│   │   │
│   │   ├── presentation/
│   │   │   ├── api.py                  # Route dùng chung (health check)
│   │   │   ├── dtos.py                 # Base DTO (RequestDTO, ResponseDTO, EntityResponseDTO)
│   │   │   └── responses.py            # Response wrapper (DataResponse, PaginatedResponse...)
│   │   │
│   │   ├── helpers/
│   │   │   └── odata_helper.py         # Parse OData query string
│   │   │
│   │   ├── utils/
│   │   │   ├── hash.py                 # bcrypt hash/verify
│   │   │   ├── uuid_tools.py           # UUID helper
│   │   │   ├── validation_types.py     # HashedSecretStr
│   │   │   └── rfc_9457.py             # RFC 9457 error response builder
│   │   │
│   │   └── di.py                       # DBConnectionProvider
│   │
│   └── main.py                         # Entry point — đăng ký module và khởi động uvicorn
│
├── docs/                               # Tài liệu dự án
│   ├── shared/                         # Tài liệu chung
│   │   ├── architecture.md             # Kiến trúc tổng thể
│   │   ├── conventions.md              # Convention dự án
│   │   └── guides.md                   # Hướng dẫn phát triển
│   ├── identity/                       # Tài liệu module identity
│   ├── cv/                             # Tài liệu module cv
│   ├── search/                         # Tài liệu module search
│   └── ai/                             # Tài liệu module ai
│
├── http/                               # File test HTTP (REST Client)
│   ├── health.http
│   ├── users.http
│   ├── authen.http
│   └── candidate.http
│
├── migrations/                         # Alembic migration files
│   └── versions/
│
├── .env.example                        # Mẫu biến môi trường
├── .gitignore
├── alembic.ini                         # Cấu hình Alembic
├── pyproject.toml                      # Cấu hình project và dependencies
├── ruff.toml                           # Cấu hình Ruff linter
└── COMMITS.md                          # Quy tắc viết commit message
```

### Phân chia module CV

Module `cv/` được chia thành 3 sub-module dựa trên trách nhiệm:

| Sub-module | Câu hỏi trả lời | Tables |
|---|---|---|
| `cv/profile` | CV này của ai, thông tin tổng quan? | `candidate`, `cv`, `cvLevel` |
| `cv/content` | Nội dung bên trong CV là gì? | `skill`, `cvSkill`, `project`, `education`, `workExperience`, `certificate`, `language`, `cvLanguage` |
| `cv/processing` | Hệ thống đã xử lý CV này như thế nào? | `cvProcessing` |

## 🛠️ Cài đặt môi trường phát triển

### Yêu cầu

- Python 3.13+
- PostgreSQL 14+
- uv

### Cài đặt

1. Clone repository về máy.

2. Cài đặt dependencies:
   ```powershell
   uv sync
   ```

3. Tạo file `.env` từ file mẫu:
   ```powershell
   Copy-Item .env.example .env
   ```

4. Cập nhật các giá trị trong `.env`.

### Chạy ứng dụng

```powershell
uv run src/main.py
```

API sẽ khởi động tại `http://localhost:8000`.

## 🔧 Cấu hình

Các biến môi trường được khai báo trong file `.env`. Xem `.env.example` để biết danh sách đầy đủ.

Các biến quan trọng:

| Biến | Mô tả | Ví dụ |
|---|---|---|
| `SERVER__ENV` | Môi trường chạy | `dev` / `prod` |
| `SERVER__PORT` | Cổng lắng nghe | `8000` |
| `SERVER__DEBUG` | Bật debug mode | `True` |
| `DATABASE__URL` | Chuỗi kết nối database | `postgresql+asyncpg://user:pass@localhost:5432/db` |
| `LOG__PATH` | Đường dẫn file log | `./.logs/app.log` |
| `RATE_LIMIT__ROOT_LIMIT` | Giới hạn request | `5/second` |

> **Lưu ý**: Nếu không set `SERVER__SSL_CERTFILE` và `SERVER__SSL_KEYFILE`, server sẽ chạy HTTP. Đặt cả hai để bật HTTPS.

### Database

- Kết nối cấu hình qua `DATABASE__URL`.
- Bảng được tạo tự động khi khởi động ứng dụng (không cần migration thủ công).

## 📚 API Documentation

Sau khi chạy server, truy cập:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

## ⚙️ Giao diện quản trị

- **Admin Panel**: `http://localhost:8000/admin`

## 🩺 Health Check

Kiểm tra trạng thái server và kết nối database:

```
GET http://localhost:8000/api/v1/health/
```

Response mẫu khi hệ thống hoạt động bình thường:

```json
{
  "success": true,
  "data": {
    "message": "ok",
    "healthy": true,
    "db": {
      "connected": true,
      "message": "ok"
    }
  }
}
```

## 🧪 Test và Lint

Chạy test:
```powershell
uv run pytest
```

Chạy linter:
```powershell
uv run ruff check .
```

## 🤝 Đóng góp

1. Xem quy tắc commit tại [COMMITS.md](COMMITS.md).
2. Tuân thủ kiến trúc và pattern hiện có.
3. Viết test cho tính năng mới.
4. Dùng type hint xuyên suốt.
5. Chạy `ruff check` trước khi commit.

## 📄 Giấy phép

Dự án sử dụng [MIT License](LICENSE.md).
