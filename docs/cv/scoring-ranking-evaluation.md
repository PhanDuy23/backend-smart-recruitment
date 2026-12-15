# Đo chất lượng Matching, Scoring & Ranking (JD–CV)

Tài liệu này **tách bạch** với [extraction-accuracy-evaluation.md](./extraction-accuracy-evaluation.md).

| Khía cạnh | Extract accuracy | Scoring / ranking |
|-----------|------------------|-------------------|
| Câu hỏi | AI trích xuất CV đúng chưa? | CV nào **phù hợp JD** và **thứ hạng** có khớp chuyên gia? |
| Thuật toán chính | LLM + enrich + map DB | **Python thuần** `modules/scoring/` (`FinalScore`); embedding `jd_cv_similarity` **riêng**, không vào công thức điểm |
| Ground truth | Profile HR hiệu chỉnh | Nhãn mức phù hợp (0–3) / thứ hạng recruiter |
| Công cụ đo | `extraction_baseline_json` + API accuracy | **Unit test** + **bộ fixture ranking** + metric NDCG / correlation |

Không gộp hai luồng vào một API: schema GT, metric và độ ổn định khác nhau.

---

## 1. Unit test & “property-like” test (không LLM)

**Đã có:** `tests/cv/scoring_test.py` — hard filter, từng scorer, penalty, pipeline đầy đủ.

**Bổ sung:** `tests/scoring/scoring_invariants_test.py` — invariant toàn pipeline:

- `0 ≤ final_score ≤ 100`
- `disqualified` ⇒ `final_score == 0`
- Gọi `score()` hai lần cùng input ⇒ kết quả giống hệt (**deterministic**)
- Tổng penalty áp dụng ≤ `PENALTY_MAX_TOTAL`
- Boundary kinh nghiệm tối thiểu (đúng mốc `EXP_RANGE_PENALTY_THRESHOLD_MONTHS`)

**Mock đầu vào:** dùng `build_jd_context` / `build_cv_context` (`context_builder.py`) — dict chuẩn hóa, không ORM, không Gemini.

**Property-based (Hypothesis):** chưa thêm dependency; có thể bổ sung sau. Hiện dùng parametrized + invariant thay thế.

```bash
uv run pytest tests/cv/scoring_test.py tests/scoring/ -q
```

---

## 2. Chất lượng xếp hạng (Ranking quality)

### 2.1. Chuẩn bị bộ nhãn

Mỗi **case** = một JD + danh sách CV với **relevance** do recruiter gán (gợi ý thang 0–3):

| relevance | Ý nghĩa |
|-----------|---------|
| 0 | Không đạt / lệch JD |
| 1 | Phù hợp yếu |
| 2 | Phù hợp khá |
| 3 | Rất phù hợp |

Fixture mẫu: `tests/fixtures/scoring/sample_ranking_eval.json`  
Mỗi phần tử CV: `cv_id`, `relevance`, và payload cho `build_cv_context(...)`.  
JD: payload cho `build_jd_context(...)`.

### 2.2. Chạy đánh giá offline

Module: `modules/scoring/evaluation/ranking_eval.py`

1. Với mỗi CV trong case → `ScoringService.score(ScoringInput(...))`
2. Sắp xếp theo `final_score` giảm dần (cùng quy tắc list `sort: final_score`)
3. Tính metric (`ranking_metrics.py`):
   - **NDCG@K** (K = 5, 10 hoặc toàn bộ)
   - **MRR** (relevance ≥ 2 coi là “đúng” — cấu hình được)
   - **Spearman** / **Kendall** giữa thứ hạng hệ thống và thứ hạng theo nhãn relevance

```python
from pathlib import Path
import json
from modules.scoring.evaluation.ranking_eval import evaluate_ranking_fixture

report = evaluate_ranking_fixture(Path("tests/fixtures/scoring/sample_ranking_eval.json"))
print(report)
```

Trong luận văn: 3–5 JD × 10–20 CV/JD, báo **mean NDCG@10** và correlation.

### 2.3. Embedding / similarity (tách metric)

Sort theo `final_score` và sort theo `jd_cv_similarity` là **hai thử nghiệm ranking riêng**.  
Đo embedding cần vector đã lưu DB hoặc fixture vector — không trộn vào `FinalScore` rule-based.

---

## 3. Stability & explainability

### 3.1. Độ ổn định (stability)

| Thành phần | Dao động? | Cách đo |
|------------|-----------|---------|
| `ScoringService` (rule) | **Không** — deterministic | `test_score_is_idempotent` |
| `depth_evaluation` trên CV | Có — LLM | Giữ **cùng** `CvScoringContext` (mock depth), hoặc đo variance embedding tách file |
| Extract → enrich → score E2E | Có — LLM đầu pipeline | Không dùng cho unit scoring; đo riêng như extract accuracy |

### 3.2. Giải thích (explainability)

`modules/scoring/evaluation/explainability.py` — `audit_scoring_explainability(result)`:

- Penalty trong `reasons.penalty` phải nhắc tới skill trong `penalty.missing_must_have_skills` khi có phạt
- Không được mâu thuẫn: `penalty.total == 0` nhưng reason penalty liệt kê trừ điểm (và ngược lại)
- Disqualify: reason penalty chứa chuỗi từ `disqualification_reasons`

Đây là **kiểm tra consistency** reason ↔ struct `ScoringResult`, không đảm bảo semantic 100% — recruiter vẫn đọc mẫu qualitative.

---

## 4. So với API `extraction-accuracy`

| | Extract accuracy API | Scoring / ranking |
|--|----------------------|-------------------|
| Lưu DB | `extraction_baseline_json` | `cvs.final_score`, `cvs.score` (sau chấm thật) |
| API production | `GET .../extraction-accuracy` | List/filter CV theo `final_score` (đã có) |
| Đánh giá luận văn | API + 30 CV sửa tay | **API ranking-eval** + fixture JSON + pytest |

**API đánh giá (HR JWT):** mirror extraction-accuracy; nhãn relevance lưu tại `recruitment_sessions.ranking_eval_labels_json` (migration `p08_ranking_eval_labels`).

| Method | Path | Mục đích |
|--------|------|----------|
| `GET` | `/api/v1/scoring/ranking-eval?recruitment_session_id=` | Chạy lại đo trên nhãn đã lưu → KPI + `dashboard` |
| `PUT` | `/api/v1/scoring/ranking-eval` | Lưu nhãn `{cv_id, relevance 0–3}` và trả báo cáo |
| `POST` | `/api/v1/scoring/ranking-eval/fixture` | Body JSON như `tests/fixtures/scoring/sample_ranking_eval.json` (offline, không DB) |

Query chung: `k` (NDCG@K, mặc định 10), `positive_threshold` (MRR, mặc định 2).

**Đọc response phiên (`GET` / `PUT`):**

| Khối | Dùng để vẽ |
|------|------------|
| `dashboard.overview` | KPI: `ndcg@*`, `mrr`, `spearman`, `kendall_tau` |
| `dashboard.metrics_chart.items[]` | Biểu cột metric |
| `dashboard.ranking_comparison[]` | Bảng xếp hạng: `system_rank` vs `ideal_rank`, `rank_delta` |
| `dashboard.per_cv_detail[]` | `final_score`, `relevance`, `score_detail` (component + reasons) |
| `dashboard.explainability_violations[]` | Audit lý do ↔ penalty |
| `ranking[]`, `metrics` | Raw giống script offline |

---

## 5. Gợi ý trình bày báo cáo DATN

1. **Đúng thuật toán:** bảng thành phần điểm + penalty cap (từ unit test).
2. **Đúng nghiệp vụ:** NDCG@K / Spearman trên bộ nhãn recruiter.
3. **Tách AI:** extract accuracy (LLM) vs scoring rule (deterministic) vs embedding (retrieval).
4. **Hạn chế:** quy mô nhãn, một người gán, depth LLM ảnh hưởng `S_exp` nếu không mock.

---

## 6. File liên quan

| File | Vai trò |
|------|---------|
| `src/modules/scoring/application/scoring_service.py` | Orchestrator |
| `tests/cv/scoring_test.py` | Unit scorer |
| `tests/scoring/scoring_invariants_test.py` | Invariant pipeline |
| `src/modules/scoring/evaluation/ranking_metrics.py` | NDCG, MRR, correlation |
| `src/modules/scoring/evaluation/ranking_eval.py` | Chạy fixture |
| `src/modules/scoring/evaluation/explainability.py` | Audit reasons |
| `tests/fixtures/scoring/sample_ranking_eval.json` | Ví dụ case |
| `src/modules/scoring/presentation/api/ranking_eval.py` | API đo & dashboard |
| `src/modules/scoring/evaluation/ranking_dashboard.py` | Tổng hợp biểu đồ |
| `src/modules/scoring/application/services/session_ranking_eval.py` | Chấm CV thật trong phiên |