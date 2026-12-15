# Chương: Kỹ thuật và công nghệ chấm điểm CV theo mô tả công việc

Tài liệu tổng hợp mô tả **bài toán**, **nguyên tắc thiết kế**, **luồng xử lý dữ liệu** và **thuật toán chấm điểm đa tiêu chí (FinalScore)** của hệ thống tuyển dụng thông minh. Nội dung bám sát triển khai trong module `src/modules/scoring/` và pipeline trích xuất CV (`src/modules/cv/`, `src/modules/ai/`).

---

## 1. Bối cảnh và mục tiêu

### 1.1. Bài toán

Hệ thống hỗ trợ nhà tuyển dụng **xếp hạng tinh (fine-grained ranking)** danh sách CV ứng tuyển cùng một **Job Description (JD)** trong một **phiên tuyển dụng (recruitment session)**. Đầu vào là CV ở dạng file (PDF, DOCX, …) hoặc email kèm đính kèm; đầu ra là **điểm tổng hợp** trên thang 0–100, kèm **phân rã theo tiêu chí** và **lý do** để HR kiểm chứng nhanh.

### 1.2. Hạn chế của tiếp cận chỉ dùng embedding

Phương pháp đối sánh toàn văn CV–JD bằng **cosine similarity** trên vector embedding thường cho điểm dồn cục: phần lớn CV IT đều có độ tương đồng ngữ nghĩa cơ bản với JD, trong khi không phân biệt được ứng viên **đã làm thật** với ứng viên **chỉ liệt kê từ khóa** (keyword stuffing). Vì vậy, **điểm xếp hạng chính (FinalScore)** được thiết kế theo hướng **rule-based đa tiêu chí**, có bằng chứng ngữ cảnh; embedding chỉ phục vụ **tìm kiếm / sắp xếp theo `jd_cv_similarity`**, tách biệt khỏi công thức FinalScore.

### 1.3. Mục tiêu kỹ thuật

| Mục tiêu | Mô tả |
| :--- | :--- |
| Phân hóa điểm | Thang chuẩn hóa rõ, tránh “mọi CV đều 70–80 điểm” |
| Giải thích được | Breakdown từng thành phần, trích dẫn bằng chứng (evidence) khi có |
| Mô phỏng screening | Logic gần với cách HR IT đọc CV: level, skill có chứng minh, kinh nghiệm gần, red flags |
| Tách trách nhiệm | LLM cho định tính/chiều sâu; Python cho số học/quy tắc; embedding cho semantic search |
| Chịu lỗi | Lỗi chấm điểm không làm hỏng trạng thái extract CV đã hoàn thành |

---

## 2. Nguyên tắc thiết kế

### 2.1. Mô phỏng quy trình đọc CV của chuyên viên tuyển dụng IT

1. **Định vị nhanh:** Cấp bậc mục tiêu, tổng thời gian kinh nghiệm, trạng thái làm việc.
2. **Ma trận kỹ năng và đối chứng ngữ cảnh:** So khớp `must_have` / `nice_to_have` từ JD; phân biệt kỹ năng **proven** (xuất hiện trong kinh nghiệm/dự án) với **declared-only** (chỉ trong mục Skills).
3. **Kinh nghiệm gần và tác động:** Ưu tiên mô tả kỹ thuật cụ thể, số liệu, bài toán phức tạp — không chỉ liệt kê công nghệ.
4. **Tín hiệu rủi ro:** Nhảy việc, gap nghề nghiệp, nhồi từ khóa, vi phạm điều kiện bắt buộc.

### 2.2. Phân công công nghệ (hybrid AI)

| Lớp | Công nghệ | Vai trò trong chấm điểm |
| :--- | :--- | :--- |
| Trích xuất có cấu trúc | LLM (Gemini) + JSON Schema | `cv_structured`, domains, technical_focus, skills_used |
| Làm giàu dữ liệu | Python thuần (`CvEnrichmentService`) | Tháng kinh nghiệm, canonical skill, proven_skills, experience_stats, red_flags |
| Đánh giá chiều sâu | LLM + rubric (`DepthEvaluationService`) | `depth_evaluation` từng mục kinh nghiệm/dự án |
| Chấm điểm tổng hợp | Python rule-based (`ScoringService`) | FinalScore, penalty, hard filter |
| Vector hóa | BGE-M3 + PostgreSQL/pgvector | Tìm kiếm semantic, **không** vào FinalScore |

**Nguyên tắc:** Không dùng LLM để cộng ngày tháng hay tính điểm số học thuần túy; không gọi LLM/embedding **tại thời điểm** chạy `ScoringService.score()`.

### 2.3. Evidence-first (ưu tiên bằng chứng)

Ở bước đánh giá chiều sâu, mô hình phải xuất `evidence_quote` — trích dẫn ngắn từ mô tả CV — trước khi gán điểm rubric. Trường này phục vụ audit và giao diện HR; **không** đưa trực tiếp vào công thức số của FinalScore (chỉ dùng các chỉ số số hóa: complexity, impact, ownership).

---

## 3. Kiến trúc luồng xử lý tổng thể

Sau khi người dùng upload CV (hoặc nhận qua Gmail), worker bất đồng bộ thực hiện pipeline extract; cuối pipeline kích hoạt chấm điểm và embedding song song (embedding không chặn chấm điểm).

```mermaid
flowchart TB
    subgraph intake [Nạp CV]
        A[Upload / Email intake]
        B[Lưu file S3 + cv_files]
    end

    subgraph extract [Trích xuất]
        C[Đọc PDF/DOCX/OCR]
        D[LLM GeminiCVSchema]
        E[CvEnrichmentService]
        F[Persist PostgreSQL]
    end

    subgraph post [Hậu xử lý]
        G[DepthEvaluationService LLM]
        H[CvScoringOrchestrator]
        I[Embedding BGE-M3 pgvector]
    end

    A --> B --> C --> D --> E --> F
    F --> G
    F --> H
    F --> I
    H --> J[(cvs.final_score + cvs.score JSONB)]
    I --> K[(cv_embeddings)]
```

**Thứ tự logic (theo tài liệu pipeline CV v2):**

1. Trích xuất văn bản từ tài liệu.
2. LLM trích xuất profile có cấu trúc.
3. Python enrichment (thời gian, skill, red flags, …).
4. Ghi snapshot vào các bảng quan hệ (candidate, work_experiences, projects, …).
5. *(Tùy chọn, lỗi không fail job)* LLM chấm chiều sâu từng mục kinh nghiệm/dự án.
6. **Chấm điểm theo JD** của recruitment session → lưu `final_score`, `score`.
7. *(Nền)* Sinh embedding theo từng section CV.

Sơ đồ sequence chi tiết: `docs/planuml/sequence/seq-cv-extraction.puml`, `seq-cv-depth-score-embed.puml`.

---

## 4. Chuẩn bị dữ liệu phục vụ chấm điểm

### 4.1. Job Description có cấu trúc (JD v2)

JD được lưu dưới dạng JSON có cấu trúc, gồm các trường quan trọng cho scoring:

- `level`, `scoring_weights` (hoặc dùng preset theo level),
- `must_have_skills`, `nice_to_have_skills` (canonical, `min_proficiency`),
- `min_experience_months`, `max_experience_months` (min tham gia penalty),
- `domains`, `technical_focus`,
- `education` (`required_degree`, `is_strict`, `preferred_majors`, …),
- `languages`, `certifications`.

HR có thể rà soát/chỉnh JD trước khi chốt tiêu chí — điểm CV phản ánh JD tại **thời điểm chấm** sau extract.

### 4.2. Trích xuất và làm giàu CV

**Trích xuất LLM** gán nhãn ngữ cảnh ngay trên từng mục kinh nghiệm/dự án: `domains`, `technical_focus`, `skills_used` (kỹ năng có bằng chứng trong mô tả).

**Enrichment Python** bổ sung các trường phục vụ rule scoring:

| Nhóm | Ví dụ output |
| :--- | :--- |
| Thời gian | `duration_months` từng mục; `total_formal_exp_months`, `avg_tenure_months` trong `experience_stats` |
| Kỹ năng | Chuẩn hóa đồng nghĩa → `canonical`; `proven_skills` kèm `total_months_used` |
| Học vấn | `is_tech_major`, `gpa_scale` |
| Chứng chỉ | `credibility_tier` |
| Rủi ro | `red_flags`: job hopping, employment gaps, `keyword_stuffing_ratio` |
| Tổng hợp domain | `experience_stats.domains`, `experience_stats.technical_focus` gộp từ CV |

Chi tiết: `docs/cv-v2/03-enrichment-service.md`.

### 4.3. Đánh giá chiều sâu kinh nghiệm/dự án (depth evaluation)

`DepthEvaluationService` gọi Gemini **một lần** cho toàn bộ các mục (work + project) của CV, với schema cố định. Mỗi mục nhận:

| Trường | Ý nghĩa | Thang |
| :--- | :--- | :--- |
| `technical_complexity_score` | Độ phức tạp kỹ thuật (CRUD → hệ thống phân tán/tải cao) | 1–5 |
| `impact_score` | Mức tác động, ưu tiên có số liệu định lượng | 1–5 |
| `ownership_level` | Mức làm chủ công việc | Executor … Lead |
| `evidence_quote` | Trích dẫn bằng chứng từ CV | ≤ 500 ký tự |

Kết quả ghi vào cột JSONB `depth_evaluation` trên `work_experiences` và `projects`. **Thất bại bước này không làm fail job extract**; scorer dùng điểm fallback khi thiếu depth.

---

## 5. Mô hình chấm điểm đa tiêu chí (FinalScore)

### 5.1. Công thức tổng quát

Các thành phần $S_i$ chuẩn hóa về $[0, 100]$. Trọng số $w_i$ thỏa $\sum w_i = 1$:

$$
\text{FinalScore} = \text{clamp}\Big(
w_{\text{tech}} S_{\text{tech}}
+ w_{\text{exp}} S_{\text{exp\_depth}}
+ w_{\text{dom}} S_{\text{domain}}
+ w_{\text{edu}} S_{\text{edu}}
+ w_{\text{lang}} S_{\text{lang\_cert}}
- P_{\text{penalty}},\ 0,\ 100
\Big)
$$

$P_{\text{penalty}}$ là **điểm trừ trực tiếp** (không nhân trọng số), có trần tổng (ví dụ 45 điểm trong cấu hình hiện tại).

### 5.2. Trọng số động theo cấp bậc tuyển dụng

Thứ tự ưu tiên nguồn trọng số:

1. `JD.scoring_weights` do HM cấu hình,
2. Preset theo `JD.level`,
3. Mặc định level Middle.

| Level | $w_{\text{tech}}$ | $w_{\text{exp}}$ | $w_{\text{dom}}$ | $w_{\text{edu}}$ | $w_{\text{lang}}$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| Intern | 0,30 | 0,15 | 0,10 | 0,30 | 0,15 |
| Fresher | 0,35 | 0,20 | 0,10 | 0,25 | 0,10 |
| Junior | 0,35 | 0,25 | 0,15 | 0,15 | 0,10 |
| **Middle** | **0,35** | **0,30** | **0,20** | **0,10** | **0,05** |
| Senior | 0,30 | 0,35 | 0,25 | 0,05 | 0,05 |
| Lead | 0,25 | 0,40 | 0,25 | 0,05 | 0,05 |

**Rationale:** Intern/Fresher tăng trọng số học vấn và nền tảng; Senior/Lead tăng chiều sâu kinh nghiệm và khớp domain.

### 5.3. Luồng thực thi trong `ScoringService`

```
HardFilter.check()           → disqualify sớm (final_score = 0)
    ↓
TechSkillsScorer             → S_tech + chi tiết từng skill
ExpDepthScorer               → S_exp_depth + chi tiết từng mục
DomainScorer                 → S_domain
EducationScorer              → S_edu
LangCertScorer               → S_lang_cert
    ↓
PenaltyCalculator            → P_penalty
    ↓
Aggregate + clamp            → FinalScore
    ↓
Build ScoringReasons         → câu tóm tắt tiếng Việt per tiêu chí
```

`CvScoringOrchestrator` là lớp duy nhất truy cập DB: load CV + enrichment + JD qua recruitment session, gọi `ScoringService`, persist `cvs.final_score` và `cvs.score` (JSONB).

---

## 6. Chi tiết từng thành phần điểm

### 6.1. $S_{\text{tech}}$ — Khớp kỹ năng kỹ thuật

**Mục tiêu:** Phân biệt kỹ năng **đã chứng minh trong công việc** với kỹ năng **chỉ khai báo**.

**Phân loại bằng chứng:**

| Loại | Điều kiện | Hệ số / quy tắc |
| :--- | :--- | :--- |
| Proven | Canonical có trong `proven_skills` (từ work/project) | Điểm theo `months_used` và `min_proficiency` JD |
| Declared-only | Có trong `cv_skills` nhưng không proven | Hệ số thấp (ví dụ 0,25 so với proven đầy đủ) |
| Missing | Không proven và không declared | 0 |

**Cấu trúc trong $S_{\text{tech}}$:**

- Nhóm **must_have** chiếm ~80% điểm thành phần tech.
- Nhóm **nice_to_have** ~20% — chỉ tính skill **proven**, mang tính thưởng, không che thiếu must_have.

Với từng must_have, hệ số trần theo `min_proficiency` trên JD (`basic` / `working` / `strong`). Thời gian sử dụng skill proven được **cap theo level** (ví dụ Junior tối đa 24 tháng tính vào điểm) để tránh CV senior giả tạo bằng một skill duy nhất kéo dài.

JD không khai báo skill → điểm tech mặc định 100 (không phạt vì thiếu tiêu chí).

### 6.2. $S_{\text{exp\_depth}}$ — Chiều sâu kinh nghiệm và năng lực thực thi

Đây là tiêu chí tạo **độ phân hóa lớn nhất** giữa làm surface/CRUD và giải quyết bài toán phức tạp.

**Với mỗi** work_experience và project (work có trọng số loại cao hơn project):

1. Lấy `technical_complexity_score`, `impact_score` (1–5); nếu thiếu depth → fallback cố định.
2. `base_score = ((complexity + impact) / 2) / 5 × 100`.
3. Nhân hệ số **ownership**: Executor 0,60 → Lead 1,00.
4. Nhân hệ số **loại mục** (ưu tiên kinh nghiệm làm việc).

**Tổng hợp CV** — tránh bị kéo xuống bởi dự án đồ án đầu đời:

$$
S_{\text{exp\_depth}} = 0{,}6 \cdot \bar{S}_{\text{top3}} + 0{,}4 \cdot \bar{S}_{\text{all}}
$$

trong đó $\bar{S}_{\text{top3}}$ là trung bình điểm của ba mục cao nhất.

**Lưu ý:** `min_experience_months` của JD **không** giảm $S_{\text{exp\_depth}}$ (tránh double-count); chỉ tham gia **penalty** (mục 6.7).

### 6.3. $S_{\text{domain}}$ — Khớp domain và trọng tâm kỹ thuật

Tính **thuần rule-based** trên danh sách có cấu trúc — **không** dùng embedding trong FinalScore.

- `domain_match = |domains_CV ∩ domains_JD| / |domains_JD|` (JD rỗng → 1,0).
- `focus_match` tương tự với `technical_focus`.

$$
S_{\text{domain}} = 100 \times (0{,}60 \times \text{domain\_match} + 0{,}40 \times \text{focus\_match})
$$

JD không yêu cầu cả domain lẫn focus → điểm mặc định 75.

### 6.4. $S_{\text{edu}}$ — Học vấn

Lấy bằng phù hợp nhất trong `educations[]`, so với `required_degree` của JD:

- Cao hơn yêu cầu, đúng bậc, thấp hơn 1 bậc, thấp hơn ≥2 bậc — mức điểm nền khác nhau.
- Bonus nhỏ: `preferred_majors`, `is_tech_major`, GPA chuẩn hóa (không để GPA lấn kinh nghiệm).

Trọng số $w_{\text{edu}}$ cao ở Intern/Fresher, thấp ở Senior/Lead — phù hợp thực tế tuyển dụng IT.

### 6.5. $S_{\text{lang\_cert}}$ — Ngoại ngữ và chứng chỉ

$$
S_{\text{lang\_cert}} = \text{clamp}(0{,}60 \times \text{lang\_score} + 0{,}40 \times \text{cert\_score},\ 0,\ 100)
$$

- Ngôn ngữ: so thang `proficiency` CV với `min_level` và `requirement_type` (required/preferred).
- Chứng chỉ: khớp tên (substring), kiểm tra hạn, phân biệt required/preferred và chứng chỉ được công nhận ngành.

JD không yêu cầu ngôn ngữ **và** không yêu cầu chứng chỉ → điểm neutral (~75), không phạt ứng viên.

### 6.6. Hard filter (loại sớm — knockout)

Trước khi tính các $S_i$, `HardFilter` kiểm tra điều kiện **không xét tiếp**:

- Hiện triển khai: `education.is_strict = true` và bậc học cao nhất CV **thấp hơn** `required_degree` → `final_score = 0`, `disqualified = true`, lý do lưu trong `score` JSON.

Khác với penalty: hard filter là **nhị phân**; penalty vẫn cho điểm thấp để phân hạng tương đối.

### 6.7. $P_{\text{penalty}}$ — Điểm phạt rủi ro

| Nguồn | Mô tả ngắn |
| :--- | :--- |
| Thiếu must_have | Trừ theo số skill thiếu, có trần nhóm |
| Thiếu kinh nghiệm tối thiểu | Sau ngưỡng grace (ví dụ 6 tháng), trừ theo tháng thiếu |
| Vi phạm ràng buộc cứng (penalty) | Ví dụ ngôn ngữ `required` không đạt |
| Red flags | Job hopping, gap việc làm dài, keyword stuffing ratio cao |

Tổng penalty bị cap trước khi trừ khỏi weighted sum. Thiếu must_have vừa **hạ $S_{\text{tech}}$** vừa có thể **tăng penalty** — HR cần đọc cả hai.

---

## 7. Khả năng giải thích và lưu trữ kết quả

### 7.1. Cấu trúc lưu trữ

| Trường DB | Kiểu | Vai trò |
| :--- | :--- | :--- |
| `cvs.final_score` | NUMERIC | Sort/filter danh sách CV, API list |
| `cvs.score` | JSONB | Toàn bộ `ScoringResult`: component scores, weights, penalty breakdown, reasons |

### 7.2. Nội dung breakdown (explainable scoring)

- **Component scores:** $S_{\text{tech}}$, $S_{\text{exp\_depth}}$, …
- **Chi tiết kỹ năng:** proven / declared_only / missing từng must_have.
- **Chi tiết kinh nghiệm:** điểm từng mục, cờ `used_fallback` nếu chưa có depth LLM.
- **Domain:** danh sách khớp/thiếu.
- **Reasons:** một câu tóm tắt tiếng Việt per tiêu chí (ví dụ “3/5 must-have proven, thiếu: Docker”).
- **Disqualification:** lý do knockout nếu có.

API: `GET /api/v1/cvs/{id}` trả breakdown; filter/list dùng `final_score` (CV chưa chấm: NULL, sort NULLS LAST).

### 7.3. Tách biệt FinalScore và jd_cv_similarity

| Metric | Cơ chế | Dùng cho |
| :--- | :--- | :--- |
| **FinalScore** | Rule đa tiêu chí + depth LLM (đã materialize) + enrichment | Xếp hạng theo JD, giải thích HR |
| **jd_cv_similarity** | Cosine embedding BGE-M3 (pgvector) | Tìm kiếm semantic, sort bổ sung |

Hai metric **độc lập** — tránh nhầm lẫn trong báo cáo và đánh giá thực nghiệm.

---

## 8. Công nghệ sử dụng (tóm tắt)

| Thành phần | Công nghệ |
| :--- | :--- |
| Backend API | FastAPI (Python) |
| Cơ sở dữ liệu | PostgreSQL, JSONB, pgvector |
| Lưu trữ file CV | Amazon S3 |
| LLM trích xuất & depth | Google Gemini (structured output / JSON Schema) |
| Embedding | `BAAI/bge-m3`, 1024 chiều, cosine |
| Worker | Poll job extract/chấm điểm bất đồng bộ |
| Frontend | React (hiển thị điểm, breakdown — ngoài phạm vi backend) |

---

## 9. Đánh giá thiết kế và hướng mở rộng

### 9.1. Ưu điểm của tiếp cận đã triển khai

- **Phân hóa tốt hơn** so với chỉ embedding nhờ proven skills và exp_depth.
- **Ổn định và tái lập** phần số học nhờ Python rule-based.
- **Giải thích được** cho người dùng nghiệp vụ.
- **Tách lỗi:** scoring fail không rollback CV đã extract.

### 9.2. Hạn chế và giả định

- Điểm depth phụ thuộc chất lượng mô tả CV và LLM; mục chưa depth dùng fallback.
- Chưa có job **re-score tự động** khi JD thay đổi sau khi CV đã chấm.
- `max_experience_months` chưa dùng trong penalty/score.
- Cross-encoder rerank top-N: chưa tích hợp vào FinalScore production.

### 9.3. Hướng cải tiến (tham khảo)

- Re-score theo sự kiện cập nhật JD.
- Knockout theo must_have có cờ `knockout` trên JD.
- Bổ sung metric semantic cho domain dưới dạng sub-score, không thay thế rule hiện tại.
- Đánh giá thực nghiệm: correlation FinalScore với quyết định HR, so sánh với baseline embedding-only.

---

## 10. Tài liệu tham chiếu trong repository

| Tài liệu | Nội dung |
| :--- | :--- |
| `docs/socring/01-objectives-and-criteria.md` | Mục tiêu và tiêu chí |
| `docs/socring/03-scoring-and-pipeline.md` | Pipeline và phân công công cụ |
| `docs/socring/rule scoring.md` | Đặc tả logic FinalScore đầy đủ |
| `docs/cv-v2/04-extraction-pipeline.md` | Luồng extract → depth → score → embed |
| `docs/ai/embed/business.md` | Nghiệp vụ embedding |
| `src/modules/scoring/` | Mã nguồn scorers và orchestrator |

---

*Tài liệu phục vụ chương kỹ thuật – công nghệ báo cáo đồ án; đồng bộ với triển khai tại thời điểm biên soạn.*