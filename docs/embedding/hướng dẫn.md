# Hướng dẫn thiết kế embedding CV ↔ JD

Nguyên tắc: **không** nhồi cả CV vào một vector. Tách theo ngữ cảnh nghiệp vụ, metadata lọc cứng, scoring rule-based tách khỏi cosine.

Kế hoạch triển khai (đã chốt **không giữ luồng cũ**): [ke-hoach-thuc-hien.md](./ke-hoach-thuc-hien.md).

---

## 1. Vector cần có

Nhiều vector cùng `cv_id`. Session lọc ở API (`recruitment_session_id`), không nhét vào text.

### 1.1 `PROFILE` (1 / CV) — cặp JD `DESCRIPTION`

`title`, `level` / `cv_level.name`, `total_months_of_experience`, `experience_stats.domains` / `technical_focus`, `proven_skills` (canonical + tháng), `languages` + certificate, `summary`.

**Không** còn embed type `SUMMARY` riêng. Tóm tắt nằm trong PROFILE.

### 1.2 `EXPERIENCE` (1 / mục work) — cặp JD `REQUIREMENTS`, **MAX** chunk

`position`, `company_name`, `employment_type`, `duration_months`, `domains`, `technical_focus`, `skills_canonical`, mô tả / trách nhiệm / thành tựu, `depth_evaluation.evidence_quote`.

### 1.3 `PROJECT` (1 / mục) — cặp JD `REQUIREMENTS`, **MAX** chunk

Cùng kiểu EXPERIENCE: tên, vai trò, thời lượng, domain, stack, nội dung, evidence. Không đưa URL.

### 1.4 `SKILLS` (1 / CV) — cặp JD `SKILLS`

Canonical ưu tiên, tháng KN, đánh dấu proven nếu trùng `proven_skills`.

### 1.5 `EDUCATION` / `CERTIFICATE` (1 / CV)

Embed để hybrid / tìm sau. **Không** vào 4 cặp sort (`final_score` đã chấm edu/cert).

### 1.6 Không đưa vào text

PII ứng viên; `processing_status`, `status`, file path; `red_flags`, `final_score`, `score`; JD `benefits` / contact.

---

## 2. Chuẩn bị text

1. **Nhãn cố định** (cùng tiếng Việt CV và JD): `Vị trí:`, `Cấp bậc:`, `Kỹ năng:`, `Kỹ năng yêu cầu:`, `Tóm tắt:`, …
2. **Canonical:** khác `name` thì `canonical (name)`.
3. Bỏ `null` / rỗng — không in `"None"`.
4. Enrichment **trước** embed.
5. Cắt ~450 token (≈ 1800 ký tự), giữ header, không cắt giữa câu nếu còn chỗ.
6. Format JD **cùng nhãn** với CV; không lẫn phúc lợi vào `DESCRIPTION`.

Template đầy đủ: [ke-hoach-thuc-hien.md](./ke-hoach-thuc-hien.md) §4.

---

## 3. Truy vấn

1. Filter metadata (session, status, skill, …).
2. `sort.field = jd_cv_similarity` — 4 cặp cosine; work/project = **MAX** trên chunk (không `chunk_index = 0`).
3. Hybrid FTS keyword (sau): must-have canonical / chứng chỉ. Không Elasticsearch.
4. Model: `BAAI/bge-m3`.

| JD | CV | Gộp |
|----|-----|------|
| `DESCRIPTION` | `PROFILE` | 1 vector |
| `SKILLS` | `SKILLS` | 1 vector |
| `REQUIREMENTS` | `EXPERIENCE` | MAX |
| `REQUIREMENTS` | `PROJECT` | MAX |

`pair_count` 0–4. Sort semantic trả `jd_match.pairs[]` (4 cặp: `similarity`, text embed JD/CV) để giải thích khớp — [jd-match-schema-mo-rong.md](./jd-match-schema-mo-rong.md). `GET /cvs/{id}`: `jd_match` vẫn `null` (chỉ list/filter sort `jd_cv_similarity`).

---

## 4. Luồng mục tiêu (đã thay luồng cũ)

```text
Extract + enrich  →  build_embed_input  →  PROFILE | SKILLS | EXPERIENCE* | PROJECT* | EDUCATION | CERTIFICATE
PATCH CV          →  lên lịch re-embed **sau** response (`BackgroundTasks`)
HM submit JD (gửi HR) →  embed nền sau response (không benefits)
Upload/extract      →  embed nền trong pipeline (worker / `create_task`), không chờ HTTP

POST /cvs/filter sort=jd_cv_similarity
  → desc↔profile, skills↔skills, req↔max(experience), req↔max(project)
```

`*` = một vector mỗi mục. Không ghi `SUMMARY`. Không prefix cũ (`có kinh nghiệm …`).

---

## Tài liệu liên quan

- [thay-doi-so-voi-cu.md](./thay-doi-so-voi-cu.md) — **changelog** cũ vs mới (API, DB, luồng)
- [ke-hoach-thuc-hien.md](./ke-hoach-thuc-hien.md)
- [06-cv-detail-json.md](../cv-v2/06-cv-detail-json.md)
- [filter-api.md](../cv/filter-api.md)
- Code: `src/modules/ai/embed/`
