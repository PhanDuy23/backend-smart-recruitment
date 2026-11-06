# Nghiệp vụ AI — Embedding CV

## Mục tiêu

Sau khi CV được upload và AI extract xong thông tin có cấu trúc, hệ thống cần encode nội dung CV thành vector để phục vụ **semantic search** — cho phép tìm kiếm CV theo ngữ nghĩa từ Job Description thay vì chỉ khớp từ khóa.

---

## Use case: UC-AI-02 — Embed CV

| Thuộc tính | Giá trị |
|---|---|
| Actor | System (gọi tự động sau UC-AI-01 extract) |
| Trigger | CV được extract thành công, `processing_status = completed` |
| Precondition | CV đã có `summary` và dữ liệu có cấu trúc trong DB |
| Postcondition | Các vector embedding được lưu vào bảng `cv_embeddings` |

### Luồng chính

1. System nhận `CvEmbedInputDTO` chứa `cv_id`, toàn bộ nội dung CV đã extract.
2. Với mỗi section có dữ liệu, system tạo DTO tương ứng và gọi service embed.
3. Mỗi service: validate nội dung → encode thành vector → lưu vào `cv_embeddings`.
4. `embedding_cv()` commit **một lần** sau các section đã gọi. **Lỗi embedding sau upload thủ công** được bắt ở use case (log + tiếp tục) — không rollback CV đã lưu; có thể bổ sung re-embed sau.

### Luồng thay thế — Re-embed

Khi CV được cập nhật (người dùng sửa thông tin extract), pipeline embed được gọi lại:
- Record cũ bị xóa (per `cv_id + embedding_type + chunk_index`)
- Record mới với vector mới được insert

### Luồng thay thế — Skip

Nếu nội dung một section rỗng hoặc chỉ có khoảng trắng, section đó bị bỏ qua, không tạo vector.

---

## Các loại embedding (EmbeddingType)

| Type | Nội dung | Chunking | Trạng thái |
|---|---|---|---|
| `SUMMARY` | Tóm tắt CV 2–3 câu do AI tạo | 1 chunk / CV | ✅ Hoàn thành |
| `PROFILE` | Tổng số năm kinh nghiệm + summary | 1 chunk / CV | 🔲 Chưa triển khai |
| `SKILLS` | Toàn bộ kỹ năng gộp lại | 1 chunk / CV | ✅ Hoàn thành (`skill_embed.py`) |
| `EXPERIENCE` | Mỗi vị trí làm việc | 1 chunk / công ty | 🔲 Chưa triển khai |
| `EDUCATION` | Toàn bộ học vấn | 1 chunk / CV | 🔲 Chưa triển khai |
| `PROJECT` | Mỗi dự án | 1 chunk / CV (gộp danh sách) | ✅ Hoàn thành (`project_embed.py`) |
| `CERTIFICATE` | Toàn bộ chứng chỉ | 1 chunk / CV | 🔲 Chưa triển khai |

---

## Model embedding

| Thuộc tính | Giá trị |
|---|---|
| Model | `BAAI/bge-m3` |
| Ngôn ngữ | Đa ngôn ngữ — hỗ trợ tiếng Việt và tiếng Anh |
| Số chiều | 1024 |
| Similarity | Cosine (normalized) |

Lý do chọn BGE-M3:
- Hỗ trợ tiếng Việt tốt hơn `all-MiniLM-L6-v2`
- 1024 chiều cho độ chính xác cao hơn với CV đa dạng
- Model mã nguồn mở, chạy local, không phụ thuộc API bên ngoài

---

## Quy tắc nghiệp vụ

| Mã | Quy tắc |
|---|---|
| BR-EMB-01 | Mỗi CV chỉ có tối đa một vector per `(embedding_type, chunk_index)` |
| BR-EMB-02 | Nội dung rỗng hoặc chỉ khoảng trắng → bỏ qua, không tạo vector |
| BR-EMB-03 | Re-embed xóa record cũ trước khi insert mới |
| BR-EMB-04 | Toàn bộ pipeline là một transaction — thành công hết hoặc rollback hết |
| BR-EMB-05 | `content_hash` (SHA-256) được lưu cùng vector để phát hiện nội dung không đổi |
| BR-EMB-06 | Khi xóa CV (`DELETE cvs`), toàn bộ embedding liên quan tự xóa theo (CASCADE) |

---

## Liên kết

- Kiến trúc kỹ thuật: [architecture.md](architecture.md)
- Thiết kế DB: [database-design.md](../overview/database-design.md)
- Tổng quan dự án: [project-overview.md](../overview/project-overview.md)
