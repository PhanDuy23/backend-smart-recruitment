# Quy tắc viết Commit Message

## Định dạng

```
type(scope): subject

body (tùy chọn)

BREAKING CHANGE: mô tả (tùy chọn)
```

- **type** và **scope** viết thường.
- **subject**: viết ở dạng mệnh lệnh, chữ thường, không có dấu chấm cuối, tối đa 48 ký tự.
- **body**: mô tả chi tiết lý do thay đổi, có thể nhiều dòng.
- **BREAKING CHANGE**: chỉ thêm khi thay đổi làm hỏng tính tương thích ngược.

---

## Type

| Type | Dùng khi |
|---|---|
| `feat` | Thêm tính năng mới |
| `fix` | Sửa bug |
| `refactor` | Refactor code, không thêm tính năng hay sửa bug |
| `perf` | Cải thiện hiệu năng |
| `style` | Thay đổi format, khoảng trắng, không ảnh hưởng logic |
| `test` | Thêm hoặc sửa test |
| `docs` | Thay đổi tài liệu |
| `build` | Thay đổi build system hoặc dependencies |
| `ci` | Thay đổi cấu hình CI/CD |
| `chore` | Các thay đổi khác không thuộc loại nào trên |

---

## Scope

| Scope | Dùng khi |
|---|---|
| `core` | Thay đổi trong `src/core/` |
| `shared` | Thay đổi trong `src/shared/` |
| `<tên module>` | Thay đổi trong `src/modules/<tên module>/` |
| `tests` | Thay đổi trong `tests/` |
| `ci` | Thay đổi cấu hình CI/CD |
| `build` | Thay đổi build system, dependencies |
| `docs` | Thay đổi tài liệu |
| `general` | Thay đổi không thuộc scope nào trên |

---

## Ví dụ

```
feat(core): add jwt authentication middleware

Added JWT middleware to validate Authorization header on protected routes.
Token is verified before the request reaches the route handler.
```

```
fix(shared): handle null value in odata filter parser

The parser was throwing an unhandled exception when the filter value
was null. Added a null check before attempting to parse the value.
```

```
refactor(ai): extract embedding logic into separate service

Moved embedding logic from the use case directly into a dedicated
EmbeddingService class to improve separation of concerns and reuse.
```

```
docs: update README with Vietnamese content
```

```
chore(build): upgrade sqlactive to 0.4.0
```
