# Embedding CV ↔ JD: thay đổi so với luồng cũ

Tài liệu tóm tắt **đã làm gì**, **khác gì** so với pipeline embed trước đây, và **ảnh hưởng** tới API / dữ liệu. Chi tiết thiết kế: [hướng dẫn.md](./hướng%20dẫn.md). Kế hoạch triển khai: [ke-hoach-thuc-hien.md](./ke-hoach-thuc-hien.md).

**Ngày cập nhật:** 2025-12-09 (theo triển khai v2).

---

## 1. Tóm tắt một dòng

Luồng cũ chỉ embed **3 phần mỏng** trên CV (`SUMMARY` raw, `SKILLS` tên, `PROJECT` gần như chỉ tên) và sort JD–CV **3 cặp** (project **chunk đầu tiên**). Luồng mới embed **đủ section** với text có nhãn tiếng Việt, JD v2, sort **4 cặp** (profile + MAX experience/project), re-embed sau PATCH CV và embed JD khi HM **submit** JD cho HR — **không giữ** logic/fallback cũ.

---



## 2. So sánh nhanh (cũ → mới)


| Hạng mục                    | Trước                                                                     | Sau                                                                                                          |
| --------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Loại vector CV được **ghi** | `SUMMARY`, `SKILLS`, `PROJECT` (1 chunk tổng project)                     | > `PROFILE`, `SKILLS`, `EXPERIENCE` (1/mục), `PROJECT` (1/mục), `EDUCATION`, `CERTIFICATE`                   |
| `SUMMARY`                   | Vector riêng, dùng trong sort                                             | **Không ghi mới**; `summary` nằm trong text `PROFILE`                                                        |
| Text CV skills              | Ghép `skill.name`, prefix cũ                                              | `canonical` + tháng + `(proven)`; prefix `Kỹ năng:`                                                          |
| Text CV project             | Kiểu `có kinh nghiệm làm dự án {name}`                                    | Đầy đủ: vai trò, mô tả, trách nhiệm, thành tựu, domain, stack, evidence                                      |
| Work experience             | **Không** embed                                                           | **Có** — 1 vector / mục làm việc                                                                             |
| JD embed production         | Chỉ test / gọi thủ công                                                   | **HM submit** gọi `embedding_jd` (lỗi log, không fail API); gửi lại sau chỉnh sửa cũng embed              |
| Input JD                    | `skills[]`, `description`, `required_experience`, `min_experience_months` | Thêm `role`, `level`, `domains`, `technical_focus`, must/nice skills, edu/lang/cert, `max_experience_months` |
| PATCH CV                    | Không re-embed                                                            | Re-embed sau khi lưu (lỗi log, không fail PATCH)                                                             |
| Sort `jd_cv_similarity`     | **3** cặp, `pair_count` 0–3                                               | **4** cặp, `pair_count` 0–4                                                                                  |
| Cặp mô tả JD                | `description` ↔ `summary`                                                 | `description` ↔ `profile`                                                                                    |
| Cặp yêu cầu KN              | `requirements` ↔ `project` (**chunk_index = 0**)                          | `requirements` ↔ **MAX**(`experience`) **và** **MAX**(`project`)                                             |
| `EDUCATION` / `CERTIFICATE` | Enum có, không ghi                                                        | Embed 1 chunk/CV (chưa vào 4 cặp sort)                                                                       |
| Formatter chung             | Rải rác `*_embed.py`                                                      | Module `src/modules/ai/embed/text/` (`cv.py`, `jd.py`, `common.py`)                                          |
| Model embedding             | `BAAI/bge-m3` (1024)                                                      | **Giữ nguyên**                                                                                               |


---



## 3. Thay đổi theo từng lớp



### 3.1 Dữ liệu trong DB (`cv_embeddings`, `jd_embeddings`)

**CV — ghi mới / re-embed**


| `embedding_type` | Thay đổi                                                                        |
| ---------------- | ------------------------------------------------------------------------------- |
| `PROFILE`        | **Mới (active):** thay vai trò sort của `SUMMARY`; 1 chunk (`chunk_index = 0`). |
| `SUMMARY`        | **Legacy:** pipeline mới **xóa** khi re-embed; sort **không đọc** nữa.          |
| `SKILLS`         | Cùng 1 chunk/CV nhưng **nội dung text** đổi (canonical, proven).                |
| `EXPERIENCE`     | **Mới:** nhiều chunk (`chunk_index` 0…n-1), `chunk_count` = số mục.             |
| `PROJECT`        | **Đổi:** nhiều chunk (1/mục), text đầy đủ thay vì chỉ tên.                      |
| `EDUCATION`      | **Mới:** 1 chunk/CV.                                                            |
| `CERTIFICATE`    | **Mới:** 1 chunk/CV.                                                            |


**Metadata JSONB** (cột `metadata` trên `cv_embeddings`):

- Chunk `EXPERIENCE` / `PROJECT`: có thể có `{ "source_id": "<uuid work_experience hoặc project>" }` để debug chunk thắng khi sort MAX.
- Các type khác: thường không cần `source_id`.

**JD**

- Vẫn 3 type: `DESCRIPTION`, `SKILLS`, `REQUIREMENTS` (mỗi type 1 chunk).
- Text build từ field JD v2 (role, level, domain, must-have skills, học vấn/ngôn ngữ/chứng chỉ trong REQUIREMENTS, …).
- **Không** embed `benefits`, thông tin liên hệ.



### 3.2 Chuẩn text đưa vào model


| Trước                                                     | Sau                                                                                               |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Summary: raw string từ extract                            | Profile: nhãn `Vị trí:`, `Cấp bậc:`, `KN: … tháng`, lĩnh vực, proven skills, ngôn ngữ, `Tóm tắt:` |
| Skills: danh sách tên                                     | `Kỹ năng: python (60 tháng, proven), kubernetes (k8s), …`                                         |
| Project: 1 dòng ngắn                                      | Block có `Dự án:`, `Vai trò:`, `Mô tả:`, `Trách nhiệm:`, `Thành tựu:`, domain, stack, evidence    |
| Work: không có                                            | Tương tự project (công ty, vị trí, thời lượng, …)                                                 |
| JD description/skills/requirements: validate tối thiểu cũ | Cùng bộ nhãn tiếng Việt với CV; requirements gộp KN, thời lượng, học vấn, ngôn ngữ, chứng chỉ     |


Quy tắc chung: bỏ field rỗng, ưu tiên `canonical`, cắt ~1800 ký tự (buffer dưới giới hạn token model). Xem [hướng dẫn.md §2](./hướng%20dẫn.md).

### 3.3 Luồng nghiệp vụ (khi nào embed chạy)

```text
Trước:
  Upload/extract CV  → embedding_cv (summary | skills | project)
  HM create/update   → (không embed)
  PATCH CV           → (không embed)

Sau:
  Upload/extract CV  → embedding_cv (profile | skills | experience* | project* | education | certificate)
  HM submit JD       → embedding_jd (description | skills | requirements)
  PATCH CV           → embedding_cv (cùng batch mới)
```

Upload/extract vẫn embed qua `embeding_main.embedding_cv` như trước; chỉ **nội dung** và **số chunk** thay đổi.

### 3.4 API `POST /cvs/filter` — sort `jd_cv_similarity`

**Contract request** không đổi (`sort.field`, `jd_cv_match_aggregate`, `recruitment_session_id`).

**Cách tính điểm** đổi:


| #   | JD type        | CV type      | Cách ghép (mới)                                 |
| --- | -------------- | ------------ | ----------------------------------------------- |
| 1   | `DESCRIPTION`  | `PROFILE`    | Cosine 1–1, `chunk_index = 0`                   |
| 2   | `SKILLS`       | `SKILLS`     | Cosine 1–1, `chunk_index = 0`                   |
| 3   | `REQUIREMENTS` | `EXPERIENCE` | **MAX** cosine trên mọi chunk experience của CV |
| 4   | `REQUIREMENTS` | `PROJECT`    | **MAX** cosine trên mọi chunk project của CV    |


- `jd_match.pair_count`: tối đa **4** (trước là 3).
- `jd_match.score`: mean hoặc sum trên **các cặp có đủ hai vector** (thiếu một phía → cặp không tính).
- **`jd_match.pairs`** (mới): luôn 4 phần tử — mỗi cặp có `similarity`, `jd_content`, `cv_content` (text trong `*_embeddings.content`), `cv_chunk_index` / `cv_source_id` cho cặp MAX experience/project.
- `GET /cvs/{id}`: `jd_match` vẫn chỉ có khi filter sort theo JD (như cũ).

Chi tiết field response: [filter-api.md](../cv/filter-api.md), [jd-match-schema-mo-rong.md](./jd-match-schema-mo-rong.md).

**Không đổi:** `final_score` (rule-based) — độc lập với `jd_cv_similarity`.

### 3.5 Code / module chính


| Vai trò               | File (mới hoặc đổi mạnh)                                                                            |
| --------------------- | --------------------------------------------------------------------------------------------------- |
| Map CV → input embed  | `src/modules/ai/embed/embeding_main.py` (`build_embed_input` đọc `CvDetailDTO` v2)                  |
| Batch encode + lưu CV | `src/modules/ai/embed/service/cv_embed_batch.py`                                                    |
| Format text CV/JD     | `src/modules/ai/embed/text/cv.py`, `jd.py`, `common.py`                                             |
| DTO gốc               | `dto/cv_embed_input.py` (bỏ `summary` top-level), `dto/jd_embed_input.py` (v2), DTO section mở rộng |
| JD pipeline           | `jd_embedding_main.py`, `service/jd_embed_batch.py`                                                 |
| Wire JD               | `src/modules/job_description/services/hm_service.py`                                                |
| Re-embed PATCH        | `src/modules/cv/application/use_cases/partial_update_cv.py`                                         |
| Sort 4 cặp + MAX      | `src/modules/cv/infrastructure/persistence/queries/cv_list_query.py`                                |
| `jd_match.pairs`      | `src/modules/cv/infrastructure/persistence/queries/jd_cv_match_pairs.py`                            |


**Vẫn tồn tại nhưng không còn là đường chính** (legacy / test cũ): `service/summary_embed.py`, `skill_embed.py`, `project_embed.py`, … — batch mới gọi `text/`* trực tiếp.

**Docs cập nhật:** `docs/cv/filter-api.md`, `docs/ai/embed/architecture.md`, `docs/ai/embed/business.md`, `docs/embedding/hướng dẫn.md`, `docs/embedding/ke-hoach-thuc-hien.md`.

---



## 4. Điều **không** thay đổi (cố ý giữ)

- Model vector: **BAAI/bge-m3**, 1024 chiều, lưu pgvector.
- Không embed PII ứng viên (email, SĐT, URL cá nhân), `red_flags`, `final_score` / `score` vào text embed.
- JD: không embed benefits / contact.
- Hybrid FTS / keyword (PostgreSQL): **phase sau** — chưa bật trong đợt này.
- Re-embed **theo type/section:** so `content_hash` — chỉ encode lại `embedding_type` (CV) hoặc section JD có text đổi; type không đổi giữ nguyên vector DB (PATCH/update nhẹ không gọi model).
- Enum DB vẫn có giá trị `SUMMARY` (migration cũ); chỉ **không ghi** từ pipeline mới.

---



## 5. Ảnh hưởng dữ liệu & vận hành



### 5.1 CV / JD đã có sẵn trong DB

- Vector **cũ** (`SUMMARY`, `SKILLS`/`PROJECT` text cũ) **không** tự cập nhật.
- Sort mới:
  - Cặp description **không** dùng `SUMMARY` → CV chưa re-embed có thể **mất cặp 1** (`pair_count` thấp hơn).
  - Cặp requirements dùng MAX experience/project → CV không có chunk `EXPERIENCE`/`PROJECT` mới → **thiếu cặp 3–4**.
- **Không có fallback** sang `SUMMARY` hoặc project `chunk_index = 0` kiểu cũ.



### 5.2 Cần làm sau triển khai code

1. **Backfill / re-embed** toàn bộ CV quan trọng (upload lại, PATCH no-op không đủ nếu không trigger — nên job script hoặc re-extract).
2. **Re-embed JD** đã tạo trước khi wire HM submit (submit mới tự embed).
3. QA: so sánh thứ hạng `jd_cv_similarity` trước/sau trên cùng session (kỳ vọng **đổi** — ưu tiên khớp JD đúng hơn).



### 5.3 PATCH CV

- Mỗi PATCH thành công → gọi embed lại **toàn bộ** section (xóa type cũ trên CV đó rồi ghi lại).
- Lỗi embed: **chỉ log**, response PATCH vẫn 200 với CV mới; search có thể stale đến khi embed lại thành công.



### 5.4 HM JD submit

- Lỗi embed không rollback submit (status vẫn `PENDING_COMPLETION`).
- Gửi lại idempotent (đã `PENDING_COMPLETION`) **không** chạy embed lần nữa; sau `REQUESTED_CHANGES` → sửa → submit lại **có** embed (incremental theo hash section).
- JD với `required_experience = ''` vẫn có thể có vector REQUIREMENTS từ min/max tháng, education, languages, certifications.

---



## 6. Ma trận “có gì **thêm mới**”


| Thêm mới                          | Mô tả ngắn                                                     |
| --------------------------------- | -------------------------------------------------------------- |
| Module `embed/text/`              | Formatter thống nhất, truncate, nhãn VI                        |
| Vector `PROFILE`                  | Sort + semantic mô tả CV                                       |
| Vector `EXPERIENCE`               | Nhiều chunk; cặp MAX với JD requirements                       |
| Vector `EDUCATION`, `CERTIFICATE` | Chuẩn bị hybrid / search sau                                   |
| Metadata `source_id`              | Gắn chunk work/project với id nguồn                            |
| Sort cặp 4                        | experience MAX + project MAX tách riêng                        |
| Re-embed PATCH                    | Đồng bộ vector khi sửa tay                                     |
| JD embed on HM submit             | Vector JD sau khi HM gửi HR (bản đã hoàn thiện để review)      |
| JD input v2                       | Align với schema JD v2 / scoring                               |
| Tests                             | `tests/ai/embed/test_text_format.py`, cập nhật batch/DTO tests |


---



## 7. Ma trận “bỏ / không dùng nữa”


| Bỏ hoặc ngừng dùng                          | Ghi chú                                |
| ------------------------------------------- | -------------------------------------- |
| Ghi vector `SUMMARY`                        | Xóa khi re-embed; sort không đọc       |
| Sort `description` ↔ `summary`              | Thay bằng `profile`                    |
| Sort chỉ `project` chunk 0 cho requirements | Thay bằng MAX experience + MAX project |
| Prefix text project/skill cũ                | Không tạo lại                          |
| `CvEmbedInputDTO.summary` top-level         | Chỉ `profile.summary`                  |
| Kỳ vọng 3 cặp / `pair_count` ≤ 3            | Client nên hiểu max 4                  |


---



## 8. Checklist cho dev / QA

- [ ] CV mới sau extract: trong `cv_embeddings` có `PROFILE`, `SKILLS`, (optional) `EXPERIENCE`*,* `PROJECT`, `EDUCATION`, `CERTIFICATE`; **không** có `SUMMARY` mới.
- [ ] PATCH CV: sau sửa skill/project, vector cập nhật (hoặc log warning nếu embed fail).
- [ ] HM submit JD: có bản ghi `jd_embeddings` 3 type.
- [ ] Filter `sort.field = jd_cv_similarity`: `jd_match.pair_count` ∈ [0, 4]; `pairs` length 4; CV nhiều project → cặp project dùng chunk MAX (`cv_chunk_index` khớp chunk thắng).
- [ ] `final_score` sort vẫn hoạt động như trước.

---



## 9. Liên kết

- Thiết kế: [hướng dẫn.md](./hướng%20dẫn.md)
- Kế hoạch & template text: [ke-hoach-thuc-hien.md](./ke-hoach-thuc-hien.md)
- API filter/sort: [filter-api.md](../cv/filter-api.md)
- Schema CV detail (nguồn embed): [06-cv-detail-json.md](../cv-v2/06-cv-detail-json.md)
- Kiến trúc module: [architecture.md](../ai/embed/architecture.md)

