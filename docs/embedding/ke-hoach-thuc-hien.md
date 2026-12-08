# Kế hoạch thực hiện embedding CV ↔ JD

Tài liệu này là **kế hoạch triển khai** dựa trên [hướng dẫn.md](./hướng%20dẫn.md). Không thay thế hướng dẫn thiết kế; dùng khi viết code.

**Quyết định đã chốt**

| Hạng mục | Quyết định |
|----------|------------|
| Phạm vi | Làm đầy hướng dẫn: PROFILE, EXPERIENCE, PROJECT đầy đủ, EDUCATION, CERTIFICATE, JD v2, hybrid FTS |
| Nhiều chunk work/project | 1 vector / mục; similarity cặp = **MAX** trên các chunk |
| Sort `jd_cv_similarity` | 4 cặp (xem §5); `EDUCATION` / `CERTIFICATE` embed nhưng không vào 4 cặp |
| Model | Giữ `BAAI/bge-m3` (1024 dim, đa ngôn ngữ) |
| Hybrid | PostgreSQL FTS / `pg_trgm` — phase sau; không Elasticsearch |
| Logic cũ | **Không giữ:** không ghi `SUMMARY`, không sort `summary`/`project` chunk 0, không prefix `có kinh nghiệm`. Ưu tiên chất lượng khớp JD |

---

## 1. Mục tiêu

Sau khi hoàn thành:

1. Text đưa vào model **có nhãn ngữ cảnh**, ưu tiên `canonical` và field v2 (sau enrichment).
2. CV có đủ loại vector nghiệp vụ; JD embed **chạy trên create/update** (hiện chỉ có test).
3. Sort theo JD dùng 4 cặp cosine; work/project lấy **chunk khớp nhất**.
4. PATCH CV và backfill dữ liệu cũ không làm mất vector.
5. Keyword/FTS bổ sung tên skill/chứng chỉ mà embedding dễ bỏ sót.

Tìm kiếm semantic **không** thay scoring rule-based (`final_score`). Hai tầng độc lập: vector xếp hạng ngữ nghĩa; scoring chấm cứng theo JD.

---

## 2. Hiện trạng và gap

```text
Extract + enrich CV → embedding_cv → SUMMARY (raw) | SKILLS (tên) | PROJECT (chỉ tên)
Create/Update JD    → embedding_jd  (CHƯA WIRE production)
PATCH CV            → không re-embed
sort jd_cv_similarity
  → JD description ↔ CV summary (chunk 0)
  → JD skills      ↔ CV skills  (chunk 0)
  → JD requirements ↔ CV project (chunk 0 only)
```

| Gap | Chi tiết | File chính |
|-----|----------|------------|
| JD embed không chạy production | `embedding_jd()` chỉ gọi từ test | `jd_embedding_main.py`, `hm_service.py` |
| JD input thiếu field v2 | Chỉ `skills[]`, `description`, `required_experience`, `min_experience_months` | `dto/jd_embed_input.py` |
| PROFILE / EXPERIENCE / EDUCATION / CERTIFICATE | Enum có; batch chưa ghi DB | `cv_embed_batch.py`, `embeding_main.py` |
| Project text quá mỏng | `có kinh nghiệm làm dự án {name}` | `project_embed.py` |
| Skills không dùng `canonical` | Ghép `skill.name` | `skill_embed.py`, `build_embed_input` |
| Sort chỉ `chunk_index = 0` | CV nhiều project → bỏ chunk sau | `cv_list_query.py` |
| PATCH không re-embed | Sửa hồ sơ thủ công → vector cũ | `partial_update_cv.py` |
| BGE-M3 ~512 tokens | Text dài chưa cắt theo ý | `bge_encoder.py` |

**Giữ nguyên:** không embed PII (email, SĐT, URL ứng viên); không embed `benefits` / contact JD; không embed `red_flags` / `final_score` / `score`.

---

## 3. Nguyên tắc formatter

Module mới đề xuất: `src/modules/ai/embed/text/` (ví dụ `format.py`, `truncate.py`). Mọi service embed gọi formatter, không tự ghép chuỗi rời.

1. **Bỏ rỗng:** `None`, `""`, `[]` — không in `"None"` / `"null"`.
2. **Nhãn cố định** (cùng tiếng Việt cho CV và JD) — xem template §4.
3. **Canonical:** nếu `canonical` khác `name` (không phân biệt hoa thường) thì ghi `canonical (name)`; không thì chỉ `canonical` hoặc `name`.
4. **Enrichment trước embed:** `duration_months`, `skills_canonical`, `domains`, `technical_focus`, `proven_skills` phải có trên `CvDetailDTO` (pipeline extract đã enrich).
5. **Cắt token:** mục tiêu ≤ 450 token (buffer dưới 512). Ưu tiên giữ header; cắt `description` / `responsibilities` / `achievements` từ cuối. Không cắt giữa câu nếu còn chỗ. Một work/project **vẫn 1 vector** (cắt, không tách 2 chunk trừ khi text sau cắt vẫn vượt — khi đó mới chunk 2 theo ý: header+stack | trách nhiệm+thành tựu).
6. **`content_hash`:** SHA-256 của text cuối cùng. Re-embed skip nếu hash không đổi (phase 5).

`metadata` JSONB (cột đã có trên `cv_embeddings`):

```json
{ "source_id": "<work_experience_id hoặc project_id>" }
```

Dùng khi debug chunk thắng MAX. PROFILE / SKILLS / EDUCATION / CERTIFICATE: `source_id` không bắt buộc.

---

## 4. Map trường và template text

### 4.1 CV — `PROFILE` (1 vector / CV)

Thay `SUMMARY` raw trên sort. Nội dung `summary` **gộp vào PROFILE**.

| Nguồn `CvDetailDTO` | Đưa vào text |
|---------------------|----------------|
| `title` | Có |
| `level` hoặc `cv_level.name` | Có (ưu tiên `level`) |
| `total_months_of_experience` | Có |
| `experience_stats.domains`, `.technical_focus` | Có |
| `proven_skills[]` (`canonical`, `total_months_used`) | Top 8–12 |
| `languages[]` (`name`, `certificate`) | Có |
| `summary` | Có |
| `candidate.*`, `files`, `score` | Không |

```text
Vị trí: Senior Backend Engineer | Cấp bậc: Senior | KN: 96 tháng
Lĩnh vực: e-commerce, fintech | Trọng tâm: distributed-systems, api-design
Kỹ năng đã chứng minh: python (60 tháng), postgresql, redis, kafka
Ngôn ngữ: English (IELTS 7.5), Vietnamese
Tóm tắt: 8+ years building distributed systems and APIs.
```

Không ghi type `SUMMARY`. CV cũ chỉ có SUMMARY: cặp description không khớp cho đến khi re-embed (PATCH, extract lại, hoặc backfill). **Không** fallback sang SUMMARY.

DTO: mở rộng `ProfileEmbedInputDTO` — `title`, `level`, `domains`, `technical_focus`, `proven_skills`, `languages`; `summary` nằm trong PROFILE.

### 4.2 CV — `SKILLS` (1 vector / CV)

| Nguồn | Đưa vào text |
|-------|----------------|
| `skills[].canonical` (ưu tiên), `name` | Có |
| `months_of_experience` | Có nếu không null |
| `proven_skills` | Có thể đánh dấu `(proven)` nếu canonical trùng |

```text
Kỹ năng: python (60 tháng, proven), postgresql (36 tháng), redis, kubernetes (k8s), giao tiếp
```

Prefix hiện tại (`có kinh nghiệm `) **đổi** thành `Kỹ năng:` để khớp JD `Kỹ năng yêu cầu:`.

DTO `SkillEmbedInputDTO`: thêm `canonical: str | None`.

### 4.3 CV — `EXPERIENCE` (1 vector / mục)

Bắt buộc có `position` **hoặc** `company_name`. `chunk_index` = thứ tự mục (0..n-1); unique `(cv_id, EXPERIENCE, chunk_index)`.

| Nguồn `WorkExperienceDTO` | Đưa vào text |
|---------------------------|----------------|
| `position`, `company_name`, `employment_type` | Có |
| `duration_months` | Có |
| `domains`, `technical_focus`, `skills_canonical` | Có |
| `description`, `responsibilities`, `achievements` | Có |
| `depth_evaluation.evidence_quote` | Có |
| `start_date`, `end_date`, `location` | Không (metadata thời gian/địa điểm) |

```text
Vị trí: Senior Backend Engineer | Công ty: Tech Corp | Loại: FULL_TIME | Thời lượng: 54 tháng
Lĩnh vực: e-commerce, fintech | Trọng tâm: distributed-systems, api-design
Kỹ năng: python, postgresql, redis, kafka
Mô tả: Microservices platform for e-commerce.
Trách nhiệm: Own payment and order services.
Thành tựu: Reduced p99 latency by 40%.
Bằng chứng: Led redesign of payment service handling 2M req/day
```

DTO `WorkExperienceEmbedInputDTO`: thêm `id` (cho metadata), `employment_type`, `duration_months`, `domains`, `technical_focus`, `skills_canonical`, `evidence_quote`. `company_name` / `position` cho phép optional nếu cái kia có.

### 4.4 CV — `PROJECT` (1 vector / mục)

Cùng cấu trúc EXPERIENCE; đổi nhãn đầu.

```text
Dự án: Open Source Task Queue | Vai trò: Maintainer | Thời lượng: 72 tháng
Lĩnh vực: developer-tools | Trọng tâm: concurrency
Kỹ năng: python, redis
Mô tả: Lightweight distributed task queue in Python.
Trách nhiệm: Architecture and core library.
Thành tựu: 2k+ GitHub stars.
Bằng chứng: Designed worker pool and retry semantics
```

Không đưa `github_url` / `project_url` vào text (URL làm nhiễu). `has_public_repo` không cần embed.

DTO `ProjectEmbedInputDTO`: thêm `id`, `duration_months`, `domains`, `technical_focus`, `skills_canonical`, `evidence_quote`.

### 4.5 CV — `EDUCATION` (1 vector / CV, gộp các trường)

Không vào 4 cặp sort. Phục vụ hybrid / tìm kiếm sau.

```text
Học vấn: Bachelor, Computer Science — HCMUT (ngành kỹ thuật, GPA 3.65/4.0)
Học vấn: Master, Software Engineering — ...
```

DTO: thêm `is_tech_major`, `gpa`, `gpa_scale` (optional, bỏ nếu null).

### 4.6 CV — `CERTIFICATE` (1 vector / CV)

```text
Chứng chỉ: AWS Solutions Architect Associate (Amazon Web Services, industry_recognized)
Chứng chỉ: IELTS 7.5
```

DTO: thêm `credibility_tier`. Không đưa `credential_url`.

### 4.7 JD — `DESCRIPTION` (1 vector / JD)

| Nguồn `JobDescriptionModel` | Đưa vào text |
|-----------------------------|--------------|
| `role`, `level` | Có |
| `domains`, `technical_focus` | Có |
| `description` | Có |
| `benefits`, `contact_*`, `application_instructions` | **Không** |

```text
Vị trí: Backend Developer | Cấp bậc: Middle
Lĩnh vực: e-commerce, fintech | Trọng tâm: distributed-systems, api-design
Mô tả: <description đã strip, không lẫn phúc lợi>
```

### 4.8 JD — `SKILLS` (1 vector / JD)

Ưu tiên `must_have_skills[].canonical`, rồi `nice_to_have_skills[]`. Fallback `skills[]` (JSONB cũ) nếu must/nice rỗng.

```text
Kỹ năng yêu cầu: postgresql, redis, python
Kỹ năng nên có: kubernetes, kafka
```

### 4.9 JD — `REQUIREMENTS` (1 vector / JD)

| Nguồn | Đưa vào text |
|-------|----------------|
| `required_experience` | Có |
| `min_experience_months`, `max_experience_months` | Có |
| `education.required_degree`, `preferred_majors` | Có |
| `languages[]` (`language`, `requirement_type`, `min_level`) | Có |
| `certifications.required` / `.preferred` | Có (keyword; scoring vẫn chấm cứng) |

```text
Kinh nghiệm: <required_experience>
Thời lượng: Tối thiểu 24 tháng, tối đa 48 tháng.
Học vấn: bachelor; chuyên ngành ưu tiên: Software Engineering
Ngôn ngữ: English (required, technical_reading)
Chứng chỉ yêu cầu: AWS Certified Developer
```

Mở rộng `JdEmbedInputDTO`: `role`, `level`, `domains`, `technical_focus`, `must_have_skills`, `nice_to_have_skills`, `max_experience_months`, `education`, `languages`, `certifications`. Giữ field cũ.

`JdEmbeddingType.FULL` / `ROLE` / `BENEFITS`: **không implement** trong kế hoạch này.

---

## 5. Cặp so khớp và query MAX

### 5.1 Bốn cặp

| # | JD (`jd_embeddings`) | CV (`cv_embeddings`) | Gộp chunk CV |
|---|----------------------|----------------------|--------------|
| 1 | `DESCRIPTION` | `PROFILE` | 1 vector (`chunk_index = 0`) |
| 2 | `SKILLS` | `SKILLS` | 1 vector |
| 3 | `REQUIREMENTS` | `EXPERIENCE` | **MAX** `1 - cosine_distance` |
| 4 | `REQUIREMENTS` | `PROJECT` | **MAX** |

Cùng một vector JD `REQUIREMENTS` so với EXPERIENCE và PROJECT là **cố ý**: JD yêu cầu KN khớp cả work lẫn dự án; hai cặp độc lập, không lấy max của max giữa hai loại.

`pair_count` = số cặp **có đủ hai phía** (0–4). `score` list: `mean` hoặc `sum` như hiện tại (`jd_cv_match_aggregate`).

`jd_match` response: giữ `jd_id`, `recruitment_session_id`, `aggregate`, `pair_count`, `score`; **thêm** `pairs[4]` (điểm + `jd_content` / `cv_content` từng cặp) — xem [jd-match-schema-mo-rong.md](./jd-match-schema-mo-rong.md), `jd_cv_match_pairs.py`.

### 5.2 SQL gợi ý (MAX)

Thay outer join `PROJECT` + `chunk_index = 0` bằng subquery (SQLAlchemy: `lateral` / grouped subquery rồi join `cv_id`).

```sql
-- Điểm EXPERIENCE vs JD REQUIREMENTS
SELECT cv.cv_id,
       MAX(1 - (cv.embedding <=> jd.embedding)) AS sim
FROM cv_embeddings cv
JOIN jd_embeddings jd
  ON jd.jd_id = :jd_id
 AND jd.embedding_type = 'REQUIREMENTS'
 AND jd.chunk_index = 0
WHERE cv.embedding_type = 'EXPERIENCE'
GROUP BY cv.cv_id;
```

Tương tự `PROJECT`. PROFILE/SKILLS giữ join `chunk_index = 0`.

Nếu CV không có EXPERIENCE: cặp 3 không đếm (`sim` không cộng, `pair_count` không +1) — cùng quy tắc “chỉ cặp có vector” hiện tại.

Index: đã có `(cv_id, embedding_type, chunk_index)` unique. Cân nhắc index `(embedding_type, cv_id)` nếu EXPLAIN chậm khi MAX.

### 5.3 Luồng truy vấn sau khi xong

```text
POST /cvs/filter  (recruitment_session_id → jd_id)
  1. Metadata filter (session, status, skill keyword, ...)
  2. sort.field = jd_cv_similarity
       sim = agg( profile↔desc, skills↔skills, max(exp)↔req, max(proj)↔req )
  3. (Phase 6) cộng điểm FTS must-have nếu bật hybrid
  4. Response: jd_match trên từng CV trang hiện tại
GET /cvs/{id} → jd_match vẫn null (không đổi)
```

---

## 6. Trigger và backfill

### 6.1 CV

| Sự kiện | Hành vi |
|---------|---------|
| Extract xong (`UploadAndExtractCvHandler`) | Đã gọi `embedding_cv`. Đổi `build_embed_input` + batch. Lỗi embed: log, không rollback CV |
| PATCH CV (`PartialUpdateCvHandler`) | Sau upsert: `schedule_embedding_cv` (response trước, embed sau). Lỗi embed: log nền |
| Xóa CV | CASCADE `cv_embeddings` (đã có) |

### 6.2 JD

| Sự kiện | Hành vi |
|---------|---------|
| HM create / update JD (`hm_service.py`) | Sau commit: `schedule_embedding_jd` qua `BackgroundTasks`. Lỗi: log nền |
| Parse / verify JD làm đổi field ngữ nghĩa | Gọi lại embed |
| HR chỉ sửa `benefits` / contact | **Không** re-embed (không nằm trong text) |

### 6.3 Backfill

Script hoặc use case nội bộ (không bắt buộc HTTP public):

1. Duyệt JD `APPROVED` / `COMPLETED` (và status đang dùng cho session mở) → embed.
2. Duyệt CV `processing_status = completed` → embed.
3. Skip section nếu `content_hash` trùng text mới.
4. Re-embed CV `completed` và JD đang dùng (skip nếu `content_hash` không đổi).

Sort **đổi ngay** sang 4 cặp PROFILE / MAX experience / MAX project. CV chưa re-embed sẽ `pair_count` thấp hơn — chấp nhận để ưu tiên kết quả đúng; backfill sớm.

---

## 7. Hybrid FTS (phase 6)

Mục tiêu: bắt skill/chứng chỉ đúng chữ khi embedding làm loãng.

- **Không** Elasticsearch.
- PostgreSQL: `to_tsvector('simple', ...)` trên `skills.canonical` + tên chứng chỉ; hoặc `pg_trgm` `similarity()` / `ILIKE`.
- Kết hợp đề xuất: `final_rank = vector_score + λ * keyword_score` với `λ` nhỏ (ví dụ 0.1–0.2), `keyword_score` = tỷ lệ must-have canonical xuất hiện trên CV (đã có filter skill — FTS là điểm cộng, không thay filter session).
- Có thể tái sử dụng cột `content` của `cv_embeddings` type `SKILLS` / `CERTIFICATE` làm tsvector generated (migration riêng).

Phase 6 **sau** khi 4 cặp vector ổn định trên dữ liệu thật.

---

## 8. Phase triển khai

Khi implement code, làm theo thứ tự dưới (ưu tiên production gap trước).

### Phase 1 — Nền (formatter + DTO)

- `src/modules/ai/embed/text/`: skip-empty, nhãn, canonical merge, truncate.
- Mở rộng DTO CV/JD như §4.
- `build_embed_input` / `build_jd_embed_input` map field v2 từ `CvDetailDTO` / `JobDescriptionModel`.
- Unit test formatter (null, canonical trùng tên, cắt câu).

### Phase 2 — JD production

- Sửa `_build_chunks` + validate description/skills/requirements theo template §4.7–4.9.
- Gọi `embedding_jd` từ HM create/update (try/except log).
- Test: lưu JD → có 3 row `jd_embeddings`; benefits không có trong `content`.

### Phase 3 — CV text đầy đủ

- Batch: PROFILE, SKILLS, EXPERIENCE, PROJECT, EDUCATION, CERTIFICATE. Xóa vector `SUMMARY` cũ khi re-embed.
- DELETE theo type trước insert (EXPERIENCE/PROJECT: xóa hết type rồi insert lại toàn bộ chunk).
- Test: `build_embed_input` có canonical; project không còn chỉ tên.

### Phase 4 — Sort 4 cặp + MAX

- `cv_list_query.py`: subquery MAX EXPERIENCE và PROJECT; PROFILE thay SUMMARY.
- Cập nhật test sort similarity và `docs/cv/filter-api.md`.
- `jd_match.pair_count` tối đa 4.

### Phase 5 — PATCH + backfill + hash skip

- `PartialUpdateCvHandler` gọi embed.
- Skip encode nếu hash không đổi.
- Script/job backfill; ghi chú vận hành (chạy trước hoặc cùng lúc đổi query).

### Phase 6 — Hybrid FTS

- Migration tsvector hoặc `pg_trgm`.
- Cộng điểm keyword must-have; đo trên bộ CV/JD Việt–Anh thật.

**Ưu tiên nếu phải cắt scope giữa chừng:** Phase 2 → EXPERIENCE trong phase 3 → Phase 4 MAX → PROFILE/SKILLS → PATCH/backfill → EDUCATION/CERT → hybrid.

---

## 9. File đã chỉnh (triển khai code)

| File | Việc |
|------|------|
| `src/modules/ai/embed/text/` (mới) | Formatter + truncate |
| `src/modules/ai/embed/dto/*.py` | Field v2, canonical, JD nested |
| `src/modules/ai/embed/embeding_main.py` | `build_embed_input` đầy đủ; bỏ TODO work/edu/cert |
| `src/modules/ai/embed/service/cv_embed_batch.py` | Mọi type CV |
| `src/modules/ai/embed/service/summary_embed.py` / `skill_embed.py` / `project_embed.py` | Dùng formatter; skill/project text mới |
| `src/modules/ai/embed/service/` (mới) | `profile_embed`, `experience_embed`, `education_embed`, `certificate_embed` — hoặc gộp trong batch |
| `src/modules/ai/embed/jd_embedding_main.py` | Map JD v2 |
| `src/modules/ai/embed/service/jd_embed_batch.py` | Template JD |
| `src/modules/job_description/services/hm_service.py` | Gọi `embedding_jd` |
| `src/modules/cv/application/use_cases/partial_update_cv.py` | Re-embed sau PATCH |
| `src/modules/cv/infrastructure/persistence/queries/cv_list_query.py` | 4 cặp + MAX |
| `docs/cv/filter-api.md`, `docs/ai/embed/business.md`, `docs/ai/embed/architecture.md` | Đồng bộ trạng thái |
| `tests/ai/embed/` | Formatter, batch, JD wire, sort MAX |

---

## 10. Rủi ro và cách xử lý

| Rủi ro | Xử lý |
|--------|--------|
| CV/JD cũ chưa re-embed | `pair_count` thấp; backfill sớm — không fallback SUMMARY |
| BGE 512 tokens | Truncate có chủ đích (§3); đo `content` length trong test fixture CV dài |
| Re-embed PATCH làm chậm API | Embed sync như extract (đã chấp nhận); nếu chậm: queue background cùng worker extract |
| JD embed fail làm mất sort | Log + `pair_count` 0 / `score` null; không fail save JD |
| MAX trên nhiều chunk tốn CPU | Index type+cv_id; list đã filter session trước — số CV/trang nhỏ |
| `SUMMARY` cũ trong DB | Sort không đọc; xóa khi re-embed CV |
| Hybrid FTS lệch ngôn ngữ | Dùng config `'simple'` + canonical ASCII; test query Việt–Anh |

---

## 11. Định nghĩa xong

- Phase 2: JD mới lưu có `jd_embeddings` 3 type; `content` không chứa benefits.
- Phase 3: CV extract mới có PROFILE + EXPERIENCE (nếu có work) + PROJECT đủ mô tả.
- Phase 4: `sort.field = jd_cv_similarity` dùng 4 cặp; CV 2 work — điểm EXPERIENCE = max 2 cosine, không phải chunk 0.
- Phase 5: PATCH đổi skill → `content_hash` SKILLS đổi, vector mới.
- Phase 6: JD must-have `golang` — CV ghi đúng chữ được cộng điểm keyword dù summary không nói.

---

## Tài liệu liên quan

- [hướng dẫn.md](./hướng%20dẫn.md) — thiết kế mục tiêu và đối chiếu hiện tại
- [06-cv-detail-json.md](../cv-v2/06-cv-detail-json.md) — schema `CvDetailDTO`
- [jd-v2/schemas.md](../jd-v2/schemas.md) — JD v2
- [filter-api.md](../cv/filter-api.md) — `jd_cv_similarity`, `jd_match`
- [architecture.md](../ai/embed/architecture.md) / [business.md](../ai/embed/business.md) — module embed hiện tại
