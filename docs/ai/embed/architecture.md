# Kiến trúc module AI — Embedding

## Tổng quan

Module `ai/embed` chịu trách nhiệm encode nội dung CV thành vector để phục vụ semantic search. Sau khi AI extract xong thông tin từ CV, pipeline embedding được gọi để tạo các vector và lưu vào bảng `cv_embeddings`.

---

## Cấu trúc thư mục

```
src/modules/ai/embed/
├── embeding_main.py          # Orchestrator — điều phối toàn bộ pipeline
├── dto/                      # Input/Output DTOs
│   ├── base.py               # BaseCvEmbedDTO(cv_id) — base class
│   ├── cv_embed_input.py     # CvEmbedInputDTO — root aggregator toàn bộ CV
│   ├── embed_result.py       # EmbedResultDTO — output từ encoder
│   ├── summary.py            # SummaryEmbedInputDTO
│   ├── profile.py            # ProfileEmbedInputDTO
│   ├── skill.py              # SkillEmbedInputDTO
│   ├── work_experience.py    # WorkExperienceEmbedInputDTO
│   ├── education.py          # EducationEmbedInputDTO
│   ├── project.py            # ProjectEmbedInputDTO
│   └── certificate.py        # CertificateEmbedInputDTO
├── encoder/                  # Encoder layer — tích hợp AI model
│   ├── main.py               # Facade — điểm truy cập duy nhất từ bên ngoài
│   └── bge_encoder.py        # Implementation: BAAI/bge-m3
├── service/                  # Business logic per EmbeddingType
│   ├── summary_embed.py      # SUMMARY
│   ├── skill_embed.py        # SKILLS (gộp tên skill)
│   └── project_embed.py      # PROJECT (gộp các dự án)
└── persistence/              # ORM và domain entity
    └── entity/
        ├── cv_embedding.py        # Domain dataclass CvEmbedding
        ├── cv_embedding_model.py  # SQLAlchemy ORM model
        └── enums.py               # EmbeddingType enum
```

---

## Luồng xử lý

```
CvDetailDTO (presentation layer)
      │
      ▼
CvEmbedInputDTO          ← root aggregator: cv_id, summary, skills, ...
      │
      ▼
embedding_cv()           ← orchestrator (embeding_main.py)
      │
      ├── summary có giá trị?
      │       │
      │       ▼
      │   SummaryEmbedInputDTO
      │       │
      │       ▼
      │   embed_summary()        ← service/summary_embed.py
      │       ├── _validate()    → strip, bỏ qua nếu rỗng
      │       ├── embed(text)    → encoder/main.py (facade)
      │       │       └── bge_embed(text)  → BAAI/bge-m3 → EmbedResultDTO
      │       ├── DELETE record cũ  (manual upsert)
      │       ├── INSERT CvEmbeddingModel
      │       └── session.flush()
      │
      ├── skills có mục hợp lệ?
      │       └── embed_skills() …
      │
      ├── projects có mục hợp lệ?
      │       └── embed_projects() …
      │
      └── session.commit()       ← commit toàn bộ pipeline một lần
```

---

## Các thành phần chính

### Encoder Facade (`encoder/main.py`)

Điểm truy cập duy nhất từ bên ngoài `encoder/`. Mọi service chỉ gọi `embed(text)` mà không cần biết model cụ thể đang dùng. Để đổi model chỉ cần thay một dòng import trong file này.

```python
# Đổi từ BGE sang model khác — không cần sửa gì ở service layer
from modules.ai.embed.encoder.other_encoder import other_embed as _embed
```

### BGE-M3 Encoder (`encoder/bge_encoder.py`)

| Thuộc tính | Giá trị |
|---|---|
| Model | `BAAI/bge-m3` |
| Thư viện | `FlagEmbedding.BGEM3FlagModel` |
| Số chiều | 1024 |
| Precision | `fp16` (tốc độ nhanh hơn, đủ độ chính xác) |
| Max tokens | 512 |
| Normalize | Cosine similarity |
| Load strategy | Lazy-load singleton — chỉ tải lần đầu, reuse sau đó |

### DTO Layer

Mỗi `EmbeddingType` có một DTO input riêng, chỉ chứa các trường **mang ngữ nghĩa** để embed — bỏ các trường định danh, số liệu thô, thời gian.

| DTO | Trường giữ lại | Trường bỏ đi |
|---|---|---|
| `ProfileEmbedInputDTO` | `summary`, `total_months_of_experience` | email, phone, gender, address, URL |
| `SkillEmbedInputDTO` | `name`, `months_of_experience`, `description` | `skill_type` |
| `WorkExperienceEmbedInputDTO` | `company_name`, `position`, `description`, `responsibilities`, `achievements` | start/end date, location, employment_type |
| `EducationEmbedInputDTO` | `institution`, `degree`, `field_of_study`, `description` | start/end date, GPA |
| `ProjectEmbedInputDTO` | `name`, `role`, `description`, `responsibilities`, `achievements` | team_size, start/end date |
| `CertificateEmbedInputDTO` | `name`, `issuing_organization`, `description` | — |

### Upsert Strategy

Dùng DELETE + INSERT thay vì `ON CONFLICT UPDATE` để tránh conflict với unique constraint `(cv_id, embedding_type, chunk_index)` khi re-embed:

1. `DELETE WHERE cv_id = ? AND embedding_type = ? AND chunk_index = 0`
2. `INSERT` record mới
3. `flush()` — ghi vào transaction, chưa commit
4. Caller gọi `commit()` sau khi toàn bộ pipeline hoàn thành

### Content Hash

Mỗi record lưu `content_hash` (SHA-256 hex 64 ký tự) của text gốc. Dùng để:
- Phát hiện khi nội dung không thay đổi → skip re-embed (tối ưu tương lai)
- Debug: đối chiếu text đã dùng để tạo vector

---

## Bảng DB

### `cv_embeddings`

| Cột | Kiểu | Mô tả |
|---|---|---|
| `id` | UUID PK | |
| `cv_id` | UUID FK → cvs.id CASCADE | CV gốc |
| `embedding_type` | ENUM | Loại nội dung |
| `chunk_index` | INT default 0 | Thứ tự chunk (nếu nội dung dài) |
| `chunk_count` | INT default 1 | Tổng số chunk |
| `content` | TEXT | Text gốc đã dùng để embed |
| `content_hash` | VARCHAR(64) | SHA-256 của content |
| `embedding` | VECTOR(1024) | Vector pgvector |
| `embedding_model` | VARCHAR(100) | Tên model |
| `embedding_dim` | INT default 1024 | Số chiều |
| `metadata` | JSONB nullable | Thông tin bổ sung |
| `created_at` | TIMESTAMP | |
| `updated_at` | TIMESTAMP | |

**Unique constraint:** `(cv_id, embedding_type, chunk_index)`

**Index:** `embedding_type` — filter trước khi ANN search

PostgreSQL enum **`embeddingtype`** (tạo trong `7963bb9c721b`): nhãn **viết hoa** (`PROFILE`, `SKILLS`, …). Giá trị **`SUMMARY`** được thêm bởi migration `b2c3d4e5f6a7_embeddingtype_add_summary.py` (StrEnum Python gửi tên thành viên → `SUMMARY`).

---

## Trạng thái triển khai

| EmbeddingType | DTO | Service | Wired trong pipeline |
|---|---|---|---|
| `SUMMARY` | — | legacy | ❌ không ghi mới |
| `PROFILE` | ✅ | ✅ `text/cv.py` + `cv_embed_batch.py` | ✅ |
| `SKILLS` | ✅ | ✅ `text/cv.py` + batch | ✅ |
| `EXPERIENCE` | ✅ | ✅ batch | ✅ |
| `EDUCATION` | ✅ | ✅ batch | ✅ |
| `PROJECT` | ✅ | ✅ batch | ✅ |
| `CERTIFICATE` | ✅ | ✅ batch | ✅ |

---

## File liên quan

| File | Mô tả |
|---|---|
| `migrations/versions/7963bb9c721b_add_cv_embeddings_table.py` | Migration tạo bảng `cv_embeddings` và enable pgvector |
| `migrations/versions/b2c3d4e5f6a7_embeddingtype_add_summary.py` | Thêm `SUMMARY` vào enum `embeddingtype` |
| `src/modules/ai/embed/persistence/entity/cv_embedding_model.py` | ORM model |
| `src/modules/ai/embed/encoder/bge_encoder.py` | BGE-M3 integration |
| `docs/ai/business.md` | Business use cases |
