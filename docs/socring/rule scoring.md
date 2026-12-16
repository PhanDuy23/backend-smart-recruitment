# Đặc tả Logic Chấm Điểm Đa Tiêu Chí (`FinalScore`)

> **Module triển khai:** `src/modules/scoring/`  
> **Kích hoạt:** sau khi CV `processing_status = COMPLETED` (bước cuối pipeline upload/extract), qua `CvScoringOrchestrator` — xem [Phụ lục A](#phụ-lục-a--module-và-cấu-trúc-file).
> Xem cấu trúc module ở [Phụ lục A](#phụ-lục-a--module-và-cấu-trúc-file).

Công thức tổng quát:

$$\text{FinalScore} = \text{clamp}\Big(w_{\text{tech}} S_{\text{tech}} + w_{\text{exp}} S_{\text{exp\_depth}} + w_{\text{dom}} S_{\text{domain}} + w_{\text{edu}} S_{\text{edu}} + w_{\text{lang}} S_{\text{lang\_cert}} - P_{\text{penalty}},\; 0,\; 100\Big)$$

---

## 1. Ràng buộc chung & Nguyên tắc phân tầng

* **Phạm vi điểm thành phần ($S_{\text{tech}}, S_{\text{exp\_depth}}, S_{\text{domain}}, S_{\text{edu}}, S_{\text{lang\_cert}}$):** Chuẩn hóa về khoảng $[0, 100]$ trước khi nhân trọng số.
* **Trọng số ($w_i$):** $w_{\text{tech}} + w_{\text{exp}} + w_{\text{dom}} + w_{\text{edu}} + w_{\text{lang}} = 1.0$. Không để LLM tự sinh trọng số động cho từng CV; lấy theo cấu hình `scoring_weights` của JD (hoặc preset theo `level` ở [Phụ lục B](#phụ-lục-b--preset-trọng-số-theo-level)).
* **Ranh giới xử lý:**
  * **Code Python (`FinalScore`):** Đối chiếu `canonical`, `proven_skills`, `experience_range`, `education`, `languages`, `certifications`, `red_flags`; tính $S_{\text{tech}}$–$S_{\text{lang\_cert}}$, $P_{\text{penalty}}$ và công thức cuối. Toàn bộ trong `src/modules/scoring/` — **không** gọi LLM/embedding lúc chấm.
  * **Embedding (`pgvector`):** Phục vụ **tìm kiếm / sort `jd_cv_similarity`** — **không** nhập vào `FinalScore` hay $S_{\text{domain}}$ (mục C).
  * **LLM-as-a-Judge (bước extract):** Sinh `depth_evaluation` (`technical_complexity_score`, `impact_score`, `ownership_level`, `evidence_quote`) trên từng kinh nghiệm/dự án. Scoring chỉ **đọc** ba trường số + `ownership_level`; `evidence_quote` dùng audit/UI, không vào công thức.

---

## 2. Chi tiết cách chấm từng thành phần

### A. $S_{\text{tech}}$ — Độ khớp kỹ năng kỹ thuật (Thang $0 \text{–} 100$)
Mục tiêu là phân biệt ứng viên **thực sự dùng kỹ năng trong công việc/dự án** với ứng viên chỉ liệt kê từ khóa ở mục Skills.

* **Phân loại bằng chứng kỹ năng ở Python** (`context_builder.build_cv_context`):
  1. **Proven:** `canonical` có trong map `proven_skills` (từ enrichment: `work_experiences` / `projects`), kèm `total_months_used` (có thể `0` nếu xuất hiện nhưng chưa cộng tháng).
  2. **Declared-only:** Có trong `cv_skills` (canonical) nhưng **không** nằm trong `proven_skills` $\rightarrow$ hệ số `DECLARED_ONLY_SCORE_FACTOR = 0.25`.
  3. **Missing:** Không proven và không declared-only.
* **Cách tính điểm:**
  * Chia thành **nhóm `must_have_skills`** (tỷ trọng `0.80` trong $S_{\text{tech}}$) và **`nice_to_have_skills`** (tỷ trọng `0.20`, cộng thưởng tối đa, không lấn át thiếu `must_have`). Hằng số tại `constants.py` → `MUST_HAVE_WEIGHT_IN_TECH`.
  * Với từng kỹ năng `must_have`: hệ số trần theo `min_proficiency` trên **JD** (`basic`/`working`/`strong` $\rightarrow$ factor `0.6`/`0.8`/`1.0`; không có $\rightarrow$ `0.7`). **Không** đọc mức proficiency riêng từ CV — chỉ dùng `months_used` proven (cap theo level):

    | Level | Cap `months_used` |
    | :--- | :--- |
    | Intern | 12 tháng |
    | Fresher | 18 tháng |
    | Junior | 24 tháng |
    | Middle | 36 tháng |
    | Senior / Lead | 60 tháng |

    Hằng số đặt tại `constants.py` → `MONTHS_USED_CAP_BY_LEVEL`.
  * Với `nice_to_have`, chỉ đếm kỹ năng **proven** (không tính declared-only).
  * **Proven nhưng `months_used = 0`:** `skill_score = max(prof_factor * (months_capped/cap), prof_factor * 0.5)`.
* **Ràng buộc & Phạm vi:** $S_{\text{tech}} \in [0, 100]$. JD không có `must_have` lẫn `nice_to_have` $\rightarrow$ `DEFAULT_SCORE_NO_SKILLS = 100.0`.
* **Tín hiệu kép (có chủ ý):** thiếu must-have vừa hạ $S_{\text{tech}}$ vừa có thể bị $P_{\text{penalty}}$ mục F.1 — HR cần đọc cả component lẫn penalty.

---

### B. $S_{\text{exp\_depth}}$ — Chiều sâu kinh nghiệm & năng lực thực thi (Thang $0 \text{–} 100$)
Đây là tiêu chí tạo độ phân hóa mạnh nhất giữa người làm surface/CRUD và người giải quyết bài toán phức tạp có tác động thật.

* **Nguồn dữ liệu:** `depth_evaluation` trên `work_experiences` và `projects` (bước extract). `min_experience_months` / `max_experience_months` của JD **không** sửa $S_{\text{exp\_depth}}$ — chỉ `min` tham gia $P_{\text{penalty}}$ (F.2). `max_experience_months` **chưa** dùng trong code (không phạt, không cảnh báo trong `score` JSON).
* **Phân loại & thang điểm rubric (ví dụ thang `1–5` cho độ phức tạp và tác động, chuẩn hóa về `0–100`):**
  * **Độ phức tạp kỹ thuật (`technical_complexity_score`, `1–5`):** 1 = thao tác cơ bản/CRUD đơn giản; 2–3 = dịch vụ chuẩn, tối ưu truy vấn/API/hàng đợi ở mức vừa; 4–5 = hệ thống phân tán, tải cao, kiến trúc phức tạp, bài toán khó.
  * **Mức độ tác động (`impact_score`, `1–5`):** Có số liệu định lượng rõ ràng, cải thiện hiệu năng/chi phí/độ ổn định/doanh thu sẽ cao hơn mô tả chung chung không số liệu.
  * **Mức độ làm chủ (`ownership_level`):** map cố định trong `exp_depth_scorer` — `Executor` `0.60`, `Contributor` `0.75`, `Core Contributor` `0.85`, `Feature Owner` `0.95`, `Lead` `1.00` (label khớp output depth evaluation).
* **Cách tính điểm:**
  * Chấm từng `work_experience` và `project` (ưu tiên `work_experiences` hơn `projects`). Công thức tổng hợp tránh bị kéo tụt bởi dự án nhỏ đầu đời:
    $$S_{\text{exp\_depth}} = 0.6 \cdot \bar{S}_{\text{top3}} + 0.4 \cdot \bar{S}_{\text{all}}$$
    Trong đó $\bar{S}_{\text{top3}}$ là trung bình điểm rubric của top-3 experience/project cao nhất. Hằng số tại `constants.py` → `EXP_DEPTH_TOP_N`, `EXP_DEPTH_TOP_WEIGHT`, `EXP_DEPTH_ALL_WEIGHT`.
  * Quy đổi điểm trung bình rubric về thang `0–100` (ví dụ trung bình `3.5 / 5.0` → `70.0`).
  * **Độ liên quan stack (`stack_relevance`):** không giao skill JD → `0.25`. Có giao: `0.25 + 0.75 * max(recall, min(1, matched/3))` — skill ngoài JD không làm loãng. Item không có skill: `0.70` nếu role khớp JD, không thì `0.25`. Boost Junior/Fresher (`×1.08` khi complexity ≥ 3) áp **sau** relevance.
  * **Ràng buộc thâm niên (`experience_range`):** Xử lý **hoàn toàn ở $P_{\text{penalty}}$** (xem mục F.2), không áp thêm hệ số giảm ở đây để tránh double-counting.
* **Phạm vi:** $S_{\text{exp\_depth}} \in [0, 100]$.

---

### C. $S_{\text{domain}}$ — Độ phù hợp domain & ngữ cảnh kỹ thuật (Thang $0 \text{–} 100$)
Đo mức độ tương đồng giữa bối cảnh kinh doanh (`domains`) và trọng tâm kỹ thuật (`technical_focus`) của CV với JD.

* **Cách tính điểm (rule-based thuần, không dùng vector/embedding):**
  * **Khớp `domains`:** So khớp danh sách `domains` từ `experience_stats` của CV với `jd.domains`. Nếu JD có N domains, CV khớp K → `domain_match = K/N`. Nếu JD không có domain → `domain_match = 1.0`.
  * **Khớp `technical_focus`:** Tương tự, tỷ lệ `technical_focus` JD được tìm thấy trong CV.
  * Công thức tổ hợp:
    $$S_{\text{domain}} = 100 \cdot \big(0.60 \cdot \text{domain\_match} + 0.40 \cdot \text{focus\_match}\big)$$
    Hằng số tỷ trọng tại `constants.py` → `DOMAIN_MATCH_WEIGHT`, `FOCUS_MATCH_WEIGHT`.
* **Quyết định thiết kế:** Không dùng semantic similarity (embedding). Label list embedding chất lượng thấp (thiếu ngữ cảnh); `domain_match` + `focus_match` với data có cấu trúc từ JD v2 extract đã đủ tốt cho use case. Nếu cần semantic sau này, bổ sung thêm sub-metric mà không phá vỡ công thức hiện tại.
* **Ràng buộc & Phạm vi:** $S_{\text{domain}} \in [0, 100]$. Nếu JD không chỉ định cả `domains` lẫn `technical_focus`, trả điểm mặc định `75.0`.

---

### D. $S_{\text{edu}}$ — Học vấn (Thang $0 \text{–} 100$)
Đánh giá trình độ học vấn (`degree`), chuyên ngành (`field_of_study` / `is_tech_major`) và điểm trung bình (`gpa` trên thang `gpa_scale`) so với `jd.education`.

* **Phân loại & cách tính điểm:**
  * Lấy bằng cấp cao nhất/phù hợp nhất trong `educations[]` (theo thứ tự bậc: `none` < `college` < `bachelor` < `master` < `phd`).
  * **So với `required_degree`** (điểm nền trước bonus): cao hơn `85`; đúng bậc `78`; kém 1 bậc `50`; kém ≥2 `35`.
    * Thấp hơn bậc yêu cầu: `below_1` $\rightarrow$ `50.0`, `below_2+` $\rightarrow$ `35.0` (khi `is_strict = false`). Nếu `is_strict = true` và thiếu bậc $\rightarrow$ **hard filter** (mục 2b), không tính component scores.
  * **Chuyên ngành & GPA (cộng/trừ tinh chỉnh nhỏ):**
    * Khớp `preferred_majors`: `+8` (trần major). `is_tech_major` khi không khớp preferred: `+8`. Không phải ngành kỹ thuật: `−6`.
    * GPA: `gpa / gpa_scale`; bonus `min(max((gpa_norm - 0.6) * 25, 0), 8)` — không để GPA lấn kinh nghiệm.
  * **Trọng số yếu:** `required_degree` là `none` hoặc `college` và `is_strict = false` → chuyển trọng số `education` sang tech/exp (0.55/0.45), không để lớp điểm ~85 giống nhau cho mọi CV.
* **Ràng buộc & Phạm vi:** $S_{\text{edu}} \in [0, 100]$.

---

### E. $S_{\text{lang\_cert}}$ — Ngoại ngữ & Chứng chỉ (Thang $0 \text{–} 100$)
Đánh giá `jd.languages` và `jd.certifications` (+ `credibility_tier`, `expiration_date`).

* **Công thức (code):**
  $$S_{\text{lang\_cert}} = \text{clamp}(0.60 \cdot \text{lang\_score} + 0.40 \cdot \text{cert\_score},\; 0,\; 100)$$
  JD không yêu cầu ngôn ngữ **và** không yêu cầu chứng chỉ $\rightarrow$ `DEFAULT_SCORE_NO_LANG_CERT = 75.0`.

* **Ngoại ngữ:** Thang `beginner` … `native`.
  * Có `required`: `lang_score` khởi đầu `100`; không đạt `−20` (đồng thời F.3 `−15`/vi phạm — **không** knockout). `preferred_*` đạt thêm `+3`.
  * Chỉ `preferred_*` (không `required`): khởi đầu `50`; đạt min_level `+35`; có ngôn ngữ nhưng dưới mức `+15`; không khai báo thì giữ `50`. Không còn mặc định `lang=100` cho mọi CV.
  * TOEIC/IELTS trên CV (nếu extract map vào `proficiency`) dùng cùng thang; không có quy đổi riêng trong scorer.

* **Chứng chỉ:** Chỉ trong `cert_score`. Required khớp (substring tên) còn hạn `+40`, hết hạn `+15`; preferred `+15`; `industry_recognized` còn hạn ngoài JD `+5`. Không có cert req $\rightarrow$ `cert_score = 75`. **Thiếu cert required không** vào F.3.

---

### F. $P_{\text{penalty}}$ — Điểm phạt rủi ro & vi phạm điều kiện (Thang $\ge 0$, tính trên tổng điểm trước `clamp`)
Khác với các thành phần $S_i$ (được nhân với trọng số $w_i$), $P_{\text{penalty}}$ là **điểm trừ trực tiếp** sau khi tính tổng có trọng số nhằm xử lý các rủi ro thực tế hoặc điều kiện bắt buộc không đạt.

* **Các nguồn tạo penalty (tính bằng code Python):**
  1. **Thiếu `must_have_skills`:** `weighted_missing / total_units * 7` (trần nhóm `7`). Unit hoàn toàn missing (không proven, không declared). Trên JD Frontend, skill ngoài core (language + framework chính) có trọng số `0.5`. Nhóm `skill_or_groups` (OR) tính 1 unit; nhánh không chọn không đưa vào missing. Khi $S_{\text{tech}} < 30$, phạt nhóm skill/stuffing nhân thêm hệ số (tối thiểu `0.45`).
  2. **Lệch `experience_range`:** Chỉ `min_experience_months`. Phần thiếu **sau** ngưỡng `EXP_RANGE_PENALTY_THRESHOLD_MONTHS = 6` → trừ `1` điểm/tháng, trần `15`. `max_experience_months` **chưa** xử lý trong code.
  3. **Vi phạm hard constraint (penalty):** Mỗi vi phạm trừ `10`, trần nhóm `20`. Trong code hiện tại:
     * `languages` với `requirement_type = required` và CV không đạt `min_level` (proficiency; TOEIC ≥ 600 coi như đạt `intermediate` khi đọc chứng chỉ).
     * `education.is_strict` cũng có nhánh trong `PenaltyCalculator`, nhưng case này **đã bị loại** ở hard filter (2b) trước — nhánh edu trong penalty không chạy thực tế.
     * **`certifications.required` không** vào penalty — chỉ $S_{\text{lang\_cert}}$.
  4. **Rủi ro hồ sơ (`red_flags`):**
     * `job_hopping_detected = true` **và** thâm niên ≥ `12` tháng **và** ≥ 2 job formal `<12` tháng (loại intern/part-time): trừ `5` điểm. Intern + Fresher ngắn không bị hopping.
     * `employment_gaps_months` $> 6` (tổng gap tính từ timeline trong `CvEnrichmentService`): trừ `4` điểm.
     * Nhồi từ khóa **theo JD**: `declared_only ∩ jd_skills / claimed ∩ jd_skills`. CV không claim skill JD (UI/UX, Marketing) → `0`. Chỉ khi `depth_evaluation_complete` và tỷ lệ thiếu must-have `< 0.70`. Ngưỡng `> 0.50` → `−3`; `> 0.75` → `−8`.
* **Ràng buộc & Phạm vi:**
  * $P_{\text{penalty}} \ge 0$, trần tối đa `32` điểm (`PENALTY_MAX_TOTAL` trong `constants.py`).
  * Trước khi trừ: $P_{\text{penalty}}$ áp dụng $\min(\text{penalty.total},\; \texttt{PENALTY\_MAX\_TOTAL})$ trong `ScoringService`.
  * Sau cùng: $\text{clamp}(\text{weighted\_sum} - P_{\text{penalty}},\; 0,\; 100)$.

---

## 2b. Hard Filter (Knockout Rule)

Trước khi tính component scores, `HardFilter.check()` chạy trong `ScoringService`. Nếu `disqualified = true`:

* `final_score = 0`, `weighted_sum = 0`, `component_scores` rỗng.
* `disqualification_reasons` và `reasons.penalty` chứa lý do.
* Kết quả vẫn **lưu DB** (`cvs.final_score`, `cvs.score` JSONB); CV **vẫn** xuất hiện trong API list — frontend nên hiển thị banner (xem `05-scoring-api.md`).

**Điều kiện knockout (đã triển khai):**

* `education.is_strict = true` **và** bậc học cao nhất trong CV thấp hơn `required_degree`.

**Chưa triển khai** (có thể bổ sung sau): knockout theo từng `must_have` (`knockout = true` trên skill JD — schema JD hiện chưa có field này); knockout cert bắt buộc.

**Lý do tách hard filter khỏi penalty:** Penalty vẫn cho điểm (dù thấp) để phân hạng; hard filter là nhị phân cho điều kiện “không xét tiếp”.

Interface: `IHardFilter` tại `src/modules/scoring/domain/interfaces.py` — implement `src/modules/scoring/application/scorers/hard_filter.py`.

---

## 3. Bảng tổng hợp nhanh

| Thành phần | Thang gốc | Cơ chế tính chính | Lưu ý chống lệch điểm |
| :--- | :--- | :--- | :--- |
| $S_{\text{tech}}$ | `0 – 100` | Đối chiếu `canonical` + `proven_skills` + `min_proficiency` (`must_have` vs `nice_to_have`) | Chỉ liệt kê kỹ năng mà không có trong dự án/kinh nghiệm chỉ được điểm thấp |
| $S_{\text{exp\_depth}}$ | `0 – 100` | Rubric LLM (`complexity`, `impact`, `ownership`) + top-3/all; fallback khi thiếu depth | `evidence_quote` chỉ audit; `max_experience_months` chưa dùng |
| $S_{\text{domain}}$ | `0 – 100` | Tỷ lệ khớp `domains` & `technical_focus` (rule-based thuần, `0.60/0.40`) | Không dùng embedding; JD không yêu cầu → sub-metric đó = `1.0` |
| $S_{\text{edu}}$ | `0 – 100` | Bậc học vấn vs `required_degree`, `is_tech_major` / `preferred_majors`, GPA chuẩn hóa | Không để bằng cấp/GPA lấn át năng lực làm việc thực tế |
| $S_{\text{lang\_cert}}$ | `0 – 100` | Khớp `languages` (`requirement_type`, `min_level`) + `certifications` & `credibility_tier` | Kiểm tra hiệu lực chứng chỉ; JD không yêu cầu thì cho điểm cơ sở hợp lý |
| $P_{\text{penalty}}$ | `>= 0` (trần 45) | Thiếu must-have, thiếu `min_exp`, `language` required, `red_flags` | Edu strict $\rightarrow$ knockout (2b), không penalty; cert required chỉ trong $S_{\text{lang\_cert}}$ |

---

## Phụ lục A — Module và cấu trúc file

```
src/modules/scoring/
├── di.py
├── domain/
│   ├── constants.py
│   ├── models.py
│   └── interfaces.py
└── application/
    ├── context_builder.py
    ├── scoring_service.py
    ├── cv_scoring_orchestrator.py   # load DB → build input → score → persist
    └── scorers/
        ├── hard_filter.py
        ├── tech_skills_scorer.py
        ├── exp_depth_scorer.py
        ├── domain_scorer.py
        ├── education_scorer.py
        ├── lang_cert_scorer.py
        └── penalty_calculator.py
```

**Luồng runtime:**

1. `UploadAndExtractCvHandler` — sau `COMPLETED`, gọi `CvScoringOrchestrator.run(cv_id)` (transaction riêng; lỗi scoring **không** rollback trạng thái CV). Nếu `processing_status != completed`, orchestrator **không chấm** và xóa `final_score`/`score` cũ.
2. Orchestrator load `CvModel` + work/project/edu/cert/lang/skill rows, `JobDescriptionModel` qua `recruitment_session`, build `ScoringInput`.
3. `ScoringService.score()` — hard filter → sub-scorers → penalty → aggregate.
4. Persist `cvs.final_score` (NUMERIC, sort) + `cvs.score` (JSONB breakdown, `ScoringResult` serialized).

**Lưu ý:** Chưa có API/job re-score khi JD đổi; điểm phản ánh JD tại thời điểm chấm sau extract.

---

## Phụ lục B — Preset trọng số theo level

Preset được load tại runtime từ `constants.py` → `SCORING_WEIGHTS_PRESETS`.  
**Thứ tự ưu tiên:** `JD.scoring_weights` (do HM cấu hình) > preset theo `JD.level` > `DEFAULT_SCORING_WEIGHTS` (= preset MIDDLE).

| Level | $w_{\text{tech}}$ | $w_{\text{exp}}$ | $w_{\text{dom}}$ | $w_{\text{edu}}$ | $w_{\text{lang}}$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Intern | 0.30 | 0.15 | 0.10 | 0.30 | 0.15 |
| Fresher | 0.35 | 0.20 | 0.10 | 0.25 | 0.10 |
| Junior | 0.35 | 0.25 | 0.15 | 0.15 | 0.10 |
| **Middle** (default) | **0.35** | **0.30** | **0.20** | **0.10** | **0.05** |
| Senior | 0.30 | 0.35 | 0.25 | 0.05 | 0.05 |
| Lead | 0.25 | 0.40 | 0.25 | 0.05 | 0.05 |

**Lý do phân tầng:**
- Intern/Fresher: giáo dục và ngoại ngữ chiếm tỷ trọng cao hơn vì kinh nghiệm còn ít.
- Senior/Lead: chiều sâu kinh nghiệm và domain fit là yếu tố phân hóa chính; bằng cấp không còn quan trọng.
