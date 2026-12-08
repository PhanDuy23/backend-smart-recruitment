# CV Module v2 — Tài liệu

Phiên bản mới của module CV, áp dụng schema `cv_structured` chuẩn hóa phục vụ semantic search v2 và scoring pipeline.

## Thay đổi so với v1

| Hạng mục | V1 | V2 |
|---|---|---|
| Skills | Flat `name + months_of_experience` | Thêm `canonical` (chuẩn hóa tên), phân biệt `listed_skills` vs `proven_skills` |
| Work experience | Chỉ lưu dữ liệu thô | Thêm `duration_months`, `skills_canonical`, `domains`, `technical_focus`, `depth_evaluation` |
| Projects | Chỉ lưu dữ liệu thô | Thêm `duration_months`, `has_public_repo`, `skills_canonical`, `domains`, `technical_focus`, `depth_evaluation` |
| Education | `institution`, `degree`, `gpa` | Thêm `is_tech_major`, `gpa_scale` |
| Certificates | Thông tin cơ bản | Thêm `credibility_tier` |
| CV tổng hợp | Không có | Thêm `experience_stats`, `proven_skills`, `red_flags`, `final_score`, `score` trên bảng `cvs` |
| `employment_type` | Lowercase enum (`full_time`) | SCREAMING_CASE (`FULL_TIME`) — DB enum vốn đã uppercase (SQLAlchemy lưu NAME); chỉ cần đổi Python value + LLM schema (đã xong) |
| Enrichment | Không có | `CvEnrichmentService` — Python tính toán sau extraction |
| Depth evaluation | Không có | LLM rubric đánh giá chiều sâu kỹ thuật per work/project |

## Nguyên tắc không đổi

- **LLM chỉ trích xuất, Python tính toán.** `duration_months`, `has_public_repo`, `canonical`, `proven_skills`, `red_flags` đều do Python tính — không giao cho LLM.
- Dữ liệu cũ trong DB vẫn hoạt động bình thường. Các cột mới cho phép `NULL` và backfill sau.

## Cấu trúc tài liệu

```
docs/cv-v2/
├── README.md                   ← file này
├── 01-db-migration.md          ← Migration SQL và enum changes
├── 02-domain-and-orm.md        ← Domain entities, value objects, ORM models
├── 03-enrichment-service.md    ← Python enrichment logic
├── 04-extraction-pipeline.md   ← LLM schema changes và pipeline flow
├── 05-api-and-dtos.md          ← DTO changes và API response
└── 06-cv-detail-json.md        ← Schema JSON đầy đủ CvDetailDTO (ví dụ + bảng trường)
```

## Thứ tự triển khai

```
Phase 1 — 01-db-migration.md
    ↓
Phase 2+3 — 02-domain-and-orm.md   (song song)
    ↓
Phase 4 — 03-enrichment-service.md
    ↓
Phase 5 — 04-extraction-pipeline.md
    ↓
Phase 6+7 — 05-api-and-dtos.md     (song song với embed pipeline)
```

## Trạng thái triển khai

| Phase | File | Trạng thái |
|-------|------|-----------|
| DB Migration | `01-db-migration.md` | 📋 Chờ |
| Domain + ORM | `02-domain-and-orm.md` | 📋 Chờ |
| Enrichment Service | `03-enrichment-service.md` | 📋 Chờ |
| Extraction Pipeline | `04-extraction-pipeline.md` | 📋 Chờ |
| API + DTOs | `05-api-and-dtos.md` | 📋 Chờ |
