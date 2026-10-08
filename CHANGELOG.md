# CHANGELOG

## Mục tiêu

File này ghi lại lịch sử thay đổi đáng chú ý của project theo thời gian ngược (mới nhất ở đầu).  
Khác với commit message (ngắn gọn, kỹ thuật), CHANGELOG tập trung vào:

- **Tóm tắt thay đổi** dễ hiểu cho cả team
- **Nguy cơ lỗi** khi pull về mà không làm đủ bước
- **Hướng dẫn setup** cụ thể sau khi pull

> Mọi thay đổi ảnh hưởng đến DB schema, dependencies, hoặc cấu hình môi trường đều **bắt buộc** có entry ở đây.

---

## Template

```
## [YYYY-MM-DD] — Tiêu đề ngắn gọn

### Thay đổi
- Mô tả ngắn các file/module bị thay đổi

### Nguy cơ lỗi nếu không setup đúng
- Liệt kê các lỗi có thể gặp

### Setup sau khi pull
1. Các bước cần thực hiện theo thứ tự
```

---

## [2026-10-08] — Thêm bảng cv_embeddings và tích hợp pgvector

### Thay đổi
- Thêm dependency `pgvector>=0.3.6` vào `pyproject.toml`

### Nguy cơ lỗi nếu không setup đúng
- `type "vector" does not exist` — PostgreSQL server chưa cài pgvector extension
- `ModuleNotFoundError: pgvector` — chưa chạy `uv sync` sau khi pull

### Setup sau khi pull
1. Cài dependencies mới:
   ```powershell
   uv sync
   ```
2. Cài pgvector cho PostgreSQL server
-- Sau đó tải pgvector phù hợp từ đây: pgvector releases — có file .zip cho Windows, giải nén vào đúng thư mục PostgreSQL.
3. Chạy migration:
   ```powershell
   uv run alembic upgrade head
   ```

---
