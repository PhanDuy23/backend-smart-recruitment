# Phase 5 — Extraction Pipeline & LLM Schema Changes

## 1. Thay đổi `GeminiCVSchema`

**File:** `src/modules/ai/extract/infrastructure/extractors/gemini_schema.py`

Thêm `domains` và `technical_focus` vào `WorkSchema` và `ProjectSchema` để LLM phân loại ngữ cảnh nghiệp vụ trực tiếp khi trích xuất — thay vì suy luận sau.

### `WorkSchema` — thêm 2 fields

```python
class WorkSchema(DatedSection):
    # ... fields hiện có ...
    domains: list[str] = []
    # Ví dụ: ["Fintech", "SaaS", "HRTech"]
    # LLM phân loại từ company_name, description, responsibilities

    technical_focus: list[str] = []
    # Ví dụ: ["api_design", "database_optimization", "background_jobs"]
    # LLM phân loại từ responsibilities/achievements
```

### `ProjectSchema` — thêm 2 fields

```python
class ProjectSchema(DatedSection):
    # ... fields hiện có ...
    domains: list[str] = []
    technical_focus: list[str] = []
```

> **Không thêm** `depth_evaluation`, `skills_canonical`, `duration_months` vào `GeminiCVSchema`. Những field đó do bước riêng tính toán. Riêng `skills_used` (tên kỹ năng raw có bằng chứng trong mỗi mục) **đã được thêm** — LLM nhận diện, Python chuẩn hóa về canonical.

---

## 2. Luồng pipeline mới

```
┌─────────────────────────────────────────────────────────┐
│                   CV Upload / Email                      │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 1 — Text Extraction                               │
│  TextExtractor (PDF/DOCX → plain text)                  │
│  Kết quả: extracted_text, ocr_report                    │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 2 — LLM Extraction  (GeminiExtractor)             │
│  Input : extracted_text                                 │
│  Schema: GeminiCVSchema (có domains + technical_focus)  │
│  Output: GeminiCVSchema JSON                            │
└──────────────────────────┬──────────────────────────────┘
                           │  .to_profile()
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 3 — Python Enrichment  (CvEnrichmentService)      │
│  Tính: duration_months, has_public_repo                 │
│        canonical skills, proven_skills                  │
│        is_tech_major, gpa_scale, credibility_tier       │
│        experience_stats, red_flags                      │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 4 — Persist  (ExtractedCvDetailWriter)            │
│  Lưu CVProfile đầy đủ vào PostgreSQL                    │
└──────────────────────────┬──────────────────────────────┘
                           │  async background
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 5 — LLM Depth Evaluation  (DepthEvaluationService)│
│  Input : work_experiences + projects (text)             │
│  Output: depth_evaluation per work/project              │
│  Lưu ngược lại DB (UPDATE work_experiences, projects)   │
└──────────────────────────┬──────────────────────────────┘
                           │  async background
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 6 — Embedding  (CvEmbedBatchService)              │
│  Sinh vector cho summary, skills, work, project, edu    │
│  Lưu vào cv_embeddings (pgvector) — jd_cv_similarity    │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Step 7 — Rule scoring  (CvScoringOrchestrator)         │
│  JD của recruitment_session → FinalScore                │
│  Lưu cvs.final_score + cvs.score (JSONB)                │
│  Lỗi scoring không fail job extract (final_score null)  │
└─────────────────────────────────────────────────────────┘
```

**Các bước sau persist không block response upload.** Step 7 chạy sau `processing_status = COMPLETED`. Chi tiết: [rule scoring.md](../socring/rule scoring.md), [05-scoring-api.md](../socring/05-scoring-api.md).

---

## 3. `DepthEvaluationService` (mới)

**File:** `src/modules/ai/extract/application/services/depth_evaluation.py`

LLM đánh giá chiều sâu kỹ thuật theo rubric cố định. Chạy **sau** khi persist, không block response về client.

### Prompt rubric

```
Đánh giá mức độ kỹ thuật của mỗi mục kinh nghiệm/dự án dưới đây theo thang điểm 1–5.

Với mỗi mục, trả về JSON:
{
  "technical_complexity_score": 1-5,
  "impact_score": 1-5,
  "ownership_level": "Lead" | "Feature Owner" | "Core Contributor" | "Contributor" | "Executor",
  "evidence_quote": "<trích dẫn ngắn từ text làm bằng chứng>"
}

Quy tắc:
- technical_complexity_score: 1=CRUD đơn giản, 3=tích hợp hệ thống, 5=kiến trúc/xử lý tải cao
- impact_score: 1=không rõ, 3=cải thiện nội bộ, 5=số liệu định lượng rõ ràng
- ownership_level: suy ra từ động từ hành động (thiết kế/xây dựng=Feature Owner, hỗ trợ=Contributor...)
- evidence_quote: BẮT BUỘC trích dẫn từ text gốc, tối đa 20 từ

KHÔNG tự sáng tạo thông tin không có trong text.
```

### Output schema (Pydantic)

```python
class DepthEvaluationResult(BaseModel):
    technical_complexity_score: int = Field(ge=1, le=5)
    impact_score: int = Field(ge=1, le=5)
    ownership_level: Literal[
        'Lead', 'Feature Owner', 'Core Contributor', 'Contributor', 'Executor'
    ]
    evidence_quote: str = Field(max_length=200)
```

---

## 4. Cập nhật `extracted_cv_writer.py`

**File:** `src/modules/cv/infrastructure/persistence/extracted_cv_writer.py`

Sau khi `UpsertCvDetailHandler` lưu xong, writer enqueue depth evaluation:

```python
async def handle(self, command: UpsertCvDetailCommand) -> Result[...]:
    # ... existing code ...

    # Step 3: Enrich trước khi lưu
    enriched_command = self._apply_enrichment(command)

    # Step 4: Persist
    result = await UpsertCvDetailHandler(*repos).handle(enriched_command)

    # Step 5: Enqueue depth evaluation async (fire-and-forget)
    if result:
        cv_id = result.unwrap_value().cv.id
        await self._enqueue_depth_evaluation(cv_id)

    return result

def _apply_enrichment(self, command: UpsertCvDetailCommand) -> UpsertCvDetailCommand:
    """Gọi CvEnrichmentService, trả về command mới với profile đã được enrich."""
    ...

async def _enqueue_depth_evaluation(self, cv_id: UUID) -> None:
    """Đẩy task vào background queue (Celery / ARQ / asyncio task)."""
    ...
```

---

## 5. Cập nhật `GeminiExtractor`

**File:** `src/modules/ai/extract/infrastructure/extractors/gemini_extractor.py`

Gemini nhận `_response_json_schema()` từ `application/services/cv_extraction.py` (schema tay, không `anyOf`, đồng bộ với JD). Khi thêm field vào `WorkSchema` / `ProjectSchema`, cập nhật **cả** schema đó và model Pydantic; `response_schema()` trong `gemini_schema.py` giữ để tham chiếu/kiểm thử, không gửi lên API.

---

## 6. Lưu ý về `skills_canonical` trong work/project (đã cập nhật 2026-12-02)

Luồng hiện tại — LLM nhận diện, Python chuẩn hóa:

1. LLM trích xuất `skills_used` (mục mới trong `WorkSchema`/`ProjectSchema`):
   danh sách **tên kỹ năng raw, nguyên văn trong CV** có bằng chứng sử dụng
   trong mục đó (nhận diện theo ngữ cảnh responsibilities/achievements).
2. `CvEnrichmentService._canonical_from_llm()` ánh xạ mỗi tên raw về
   `canonical` qua `skill_synonyms.json` — LLM không tự sinh canonical
   vì không biết từ điển synonym của hệ thống.
3. `_match_skills_in_text()` (substring) chỉ còn là **fallback** hợp nhất
   sau LLM, phòng trường hợp LLM bỏ sót.
4. Kết quả hợp nhất ghi vào `skills_canonical` của work/project, rồi
   `_classify_proven_skills()` tổng hợp `proven_skills`.
