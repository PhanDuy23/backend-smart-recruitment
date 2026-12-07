# Kế hoạch Implement Scoring Pipeline

> Tài liệu này là kế hoạch triển khai cụ thể. Tham chiếu spec chấm điểm tại
> `rule scoring.md`; schema JD/CV tại `02-jd-and-cv-schemas.md`.
>
> **Trạng thái:** Phase 1–9 + orchestrator/persist **đã triển khai** tại `src/modules/scoring/`.
> Phase 0 (embedding v2) và re-score khi JD đổi **chưa** bắt buộc / chưa có API.

---

## Tổng quan luồng dữ liệu

```
CVProfile (enriched)                    JD entity (v2)
  ├── proven_skills                       ├── scoring_weights
  ├── skills (declared)                   ├── skills_config (must/nice)
  ├── work_experiences                    ├── experience_range
  │     └── depth_evaluation             ├── domains / technical_focus
  ├── projects                            ├── education
  │     └── depth_evaluation             ├── languages
  ├── educations (gpa_scale, is_tech)     └── certifications
  ├── languages
  ├── certificates (credibility_tier)
  ├── experience_stats (domains, focus)
  └── red_flags (hopping, gap, stuffing)
        ↓                                       ↓
   CvScoringContext  ←──── builder ────→  JdScoringContext
                                ↓
                           ScoringInput
                                ↓
                     [0] IHardFilter.check()
                                ↓
                     [1–5] Sub-scorers (Python thuần)
                                ↓
                     [6] IPenaltyCalculator
                                ↓
                     [7] IScoringService.aggregate()
                                ↓
                           ScoringResult (điểm + reasons)
        ↓
   CvScoringOrchestrator → cvs.final_score + cvs.score (JSONB)
        ↑
   UploadAndExtractCvHandler sau processing_status = COMPLETED
```

---

## ⚠️ Phase 0 — Cập nhật Embedding (Prerequisite)

> Embedding hiện tại dùng schema JD/CV cũ — không ảnh hưởng scoring logic
> nhưng cần cập nhật để hệ thống search/recommend sau này chính xác.

**Quyết định thiết kế `S_domain` (phương án đã chọn):**
Bỏ `semantic_sim`, chỉ dùng rule-based với 2 sub-metric:

```
S_domain = 100 * (0.60 * domain_match + 0.40 * focus_match)
```

Lý do: label list embedding chất lượng thấp; `domain_match` + `focus_match`
đã xử lý đủ tốt với data có cấu trúc từ JD v2 extract. Không cần chunk vector
mới, không cần `IVectorSearchRepo` trong scorer domain.

---

### 0a. Cập nhật JD Embedding

**File liên quan:**
- `src/modules/ai/embed/dto/jd_embed_input.py`
- `src/modules/ai/embed/service/jd_embed_batch.py`
- `src/modules/ai/embed/jd_embedding_main.py` — cập nhật `build_jd_embed_input()`

**Thay đổi cụ thể:**

1. **`JdEmbedInputDTO`** — thêm fields từ JD v2:
   ```python
   must_have_skills: list[str] = []   # canonical list (thay thế skills: list[str] cũ)
   nice_to_have_skills: list[str] = []
   domains: list[str] = []
   technical_focus: list[str] = []
   level: str | None = None
   ```
   Field `skills: list[str]` cũ giữ lại có default để không break caller cũ
   trong quá trình migration.

2. **`jd_embed_batch.py`** — cập nhật chunk `SKILLS` dùng `must_have_skills`
   thay vì `skills` cũ. Không thêm enum value mới.

3. **`build_jd_embed_input()`** — đọc từ JD v2 entity (`skills_config`,
   `domains`, `technical_focus`, `level`) thay vì `JobDescriptionModel` cũ.

4. **Backfill:** Re-embed các JD cũ để chunk `SKILLS` dùng canonical thay vì
   flat string. Chạy script off-peak sau deploy.

---

### 0b. Cập nhật CV Embedding

**File liên quan:**
- `src/modules/ai/embed/dto/work_experience.py`
- `src/modules/ai/embed/dto/project.py`
- `src/modules/ai/embed/service/cv_embed_batch.py`
- `src/modules/ai/embed/embeding_main.py` — cập nhật `build_embed_input()`

**Thay đổi cụ thể:**

1. **`WorkExperienceEmbedInputDTO`** — thêm enriched fields để vector giàu
   ngữ nghĩa hơn:
   ```python
   skills_canonical: list[str] = []           # proven skills trong experience này
   depth_evaluation_evidence: str | None = None  # evidence_quote từ depth_eval
   ```
   Text chunk sau khi cập nhật:
   ```
   "{position} at {company}: {responsibilities} {achievements}
    Skills: {skills_canonical}. {depth_evaluation_evidence}"
   ```

2. **`ProjectEmbedInputDTO`** — tương tự work experience.

3. **`build_embed_input()`** — chuyển sang đọc từ `CVProfile` enriched
   (có `experience_stats`, `proven_skills`) thay vì chỉ `CvDetailDTO`.
   Giải quyết TODO hiện có trong file ("thêm embed cho work_experiences,
   educations, certificates").

4. **Backfill:** Re-embed CV sau khi enrichment v2 hoàn tất.

---

## Phase 1 — Context Builder

**File:** `src/modules/scoring/application/context_builder.py`

Build `JdScoringContext` và `CvScoringContext` từ entity — không có logic chấm điểm.

```
JdScoringContext:
  weights → resolve theo thứ tự:
    1. JD.scoring_weights (nếu tổng = 1.0)
    2. SCORING_WEIGHTS_PRESETS[JD.level.upper()]
    3. DEFAULT_SCORING_WEIGHTS

CvScoringContext:
  proven_skills → map ProvenSkill list → dict[canonical, total_months_used]
  declared_only_skills → {s.skill.canonical for s in cv.skills} - proven_set
  all_domains / all_technical_focus → từ experience_stats
  red_flags → map RedFlags → 3 flat fields
```

**Verify:** unit test resolve weights (3 path), test CV không có proven_skills nào.

---

## Phase 2 — Hard Filter

**File:** `src/modules/scoring/application/scorers/hard_filter.py`

```
Điều kiện knockout (trả disqualified=True) — **đã code**:
  1. education.is_strict = True
     VÀ DEGREE_ORDER.index(cv_best_degree) < DEGREE_ORDER.index(jd.required_degree)

Chưa triển khai: knockout must_have (knockout=true), knockout cert.
```

Nếu `disqualified = True` → `final_score = 0`, không tính component scores; vẫn lưu DB và vẫn trả trong API list.

**Verify:** test đúng bậc + is_strict, test thấp hơn + is_strict, test không có is_strict.

---

## Phase 3 — S_tech (Kỹ năng kỹ thuật)

**File:** `src/modules/scoring/application/scorers/tech_skills_scorer.py`

```
Với mỗi must_have_skill (canonical, min_proficiency):
  evidence:
    proven_skills[canonical] → 'proven', months_used
    canonical in declared_only_skills → 'declared_only', months_used=0
    else → 'missing'

  proficiency_factor = {none: 0.7, basic: 0.6, working: 0.8, strong: 1.0}[min_proficiency]

  months_cap = MONTHS_USED_CAP_BY_LEVEL.get(level, DEFAULT_MONTHS_USED_CAP)
  months_capped = min(months_used, months_cap)

  skill_score = match evidence:
    proven        → max(proficiency_factor * (months_capped / months_cap), proficiency_factor * 0.5)
    declared_only → DECLARED_ONLY_SCORE_FACTOR                         → 0.25
    missing       → 0.0

must_have_raw = sum(skill_score) / len(must_have_skills) * 100  # [0, 100]
nice_matched  = số nice-to-have có trong proven / len(nice_to_have) * 100

S_tech = must_have_raw * MUST_HAVE_WEIGHT_IN_TECH
       + nice_matched  * NICE_TO_HAVE_WEIGHT_IN_TECH

Trả: (clamp(S_tech, 0, 100), list[SkillScoreDetail])
```

**Edge cases:** JD không có must_have → trả `DEFAULT_SCORE_NO_SKILLS = 100.0`.

**Verify:** test thiếu 1/3 must-have, test declared-only vs proven, test không có skills.

---

## Phase 4 — S_exp_depth (Chiều sâu kinh nghiệm)

**File:** `src/modules/scoring/application/scorers/exp_depth_scorer.py`

```
OWNERSHIP_FACTOR = {
  'Executor': 0.60, 'Contributor': 0.75, 'Core Contributor': 0.85,
  'Feature Owner': 0.95, 'Lead': 1.0,
}
ITEM_TYPE_WEIGHT = {'work': 1.2, 'project': 1.0}

Với mỗi work_experience và project:
  if depth_evaluation is None:
    complexity = impact = DEPTH_EVAL_FALLBACK_SCORE   # 2.0
    ownership  = DEPTH_EVAL_FALLBACK_OWNERSHIP        # 'Executor'
    used_fallback = True
  else:
    đọc từ depth_evaluation dict

  raw_score  = (complexity + impact) / 2            # thang 1–5
  item_score = (raw_score / 5.0) * 100              # thang 0–100
             * OWNERSHIP_FACTOR[ownership]
             * ITEM_TYPE_WEIGHT[item_type]

Sort all items theo item_score DESC
S_exp = EXP_DEPTH_TOP_WEIGHT * avg(top-EXP_DEPTH_TOP_N items)
      + EXP_DEPTH_ALL_WEIGHT  * avg(all items)

Trả: (clamp(S_exp, 0, 100), list[ExpItemScoreDetail])
     + has_unevaluated_items = any(used_fallback)
```

**Edge cases:** CV không có experience/project → trả `0.0`.

**Verify:** test toàn fallback, test 1 item, test work > project weight.

---

## Phase 5 — S_domain (Domain fit)

**File:** `src/modules/scoring/application/scorers/domain_scorer.py`

Không dùng vector/semantic. Thuần rule-based:

```
domain_match:
  if len(jd.domains) == 0 → 1.0  (JD không yêu cầu domain cụ thể)
  else → len(cv.all_domains ∩ jd.domains) / len(jd.domains)   # [0, 1]

focus_match:
  if len(jd.technical_focus) == 0 → 1.0
  else → len(cv.all_technical_focus ∩ jd.technical_focus) / len(jd.technical_focus)

S_domain = 100 * (0.60 * domain_match + 0.40 * focus_match)
         = clamp(S_domain, 0, 100)
```

Nếu cả hai đều rỗng → trả `DEFAULT_SCORE_NO_DOMAIN = 75.0`.

Trả: `(S_domain, {domain_matched, domain_missing, focus_matched, focus_missing})`

**Verify:** test không có domains, test khớp một phần, test cả hai rỗng.

---

## Phase 6 — S_edu (Học vấn)

**File:** `src/modules/scoring/application/scorers/education_scorer.py`

```
DEGREE_ORDER = ['none', 'college', 'bachelor', 'master', 'phd']
DEGREE_BASE_SCORES = {
  'match':    78.0,
  'above':    85.0,
  'below_1':  50.0,  # kém 1 bậc, không strict
  'below_2+': 35.0,
}

best_edu = education có DEGREE_ORDER rank cao nhất
           (tie → lấy GPA normalized cao nhất)

cv_rank = DEGREE_ORDER.index(best_edu.degree or 'none')
jd_rank = DEGREE_ORDER.index(jd.required_degree)
diff    = jd_rank - cv_rank

degree_score = DEGREE_BASE_SCORES theo diff

major_bonus:
  if best_edu.field_of_study.lower() in jd.preferred_majors_lower → +8
  elif best_edu.is_tech_major → +5

gpa_bonus:
  if best_edu.gpa và best_edu.gpa_scale:
    normalized = float(gpa) / gpa_scale          # [0, 1]
    gpa_bonus  = min(max((normalized - 0.6) * 25, 0), 8)
    # vd: 3.5/4.0 → 0.875 → (0.875 - 0.6) * 25 = 6.9

S_edu = clamp(degree_score + major_bonus + gpa_bonus, 0, 100)
Trả: (S_edu, edu_detail_dict)
```

**Edge cases:** `required_degree = 'none'` và không `preferred_majors` → `DEFAULT_SCORE_NO_EDUCATION = 75.0`.
CV không có education → nền `35.0`.

**Verify:** test đúng/cao/thấp bậc, test GPA scale 10.0, test không có education.

---

## Phase 7 — S_lang_cert (Ngoại ngữ & Chứng chỉ)

**File:** `src/modules/scoring/application/scorers/lang_cert_scorer.py`

```
LANG_LEVEL_ORDER = ['beginner','elementary','intermediate','advanced','fluent','native']

--- Ngoại ngữ ---
lang_score = 100.0
for lang_req in jd.languages (bỏ qua requirement_type == 'none'):
  cv_rank = rank proficiency tốt nhất của ngôn ngữ đó trong CV (-1 nếu không có)
  jd_rank = LANG_LEVEL_ORDER.index(lang_req.min_level or 'beginner')

  if lang_req.requirement_type == 'required' AND cv_rank < jd_rank:
    lang_score -= 20
  elif lang_req.requirement_type in ('preferred_*') AND cv_rank >= jd_rank:
    lang_score += 3  # bonus nhẹ

--- Chứng chỉ ---
if JD không có cert_required và cert_preferred:
  cert_score = 75.0  # neutral default
else:
  cert_score = 0.0
  for cert_name in jd.cert_required:
    CV khớp VÀ còn hạn → +40
    CV khớp nhưng hết hạn → +15
  for cert_name in jd.cert_preferred:
    CV khớp VÀ còn hạn → +15
  for cert in cv.certificates ngoài JD yêu cầu:
    credibility_tier == 'industry_recognized' VÀ còn hạn → +5
  cert_score = clamp(cert_score, 0, 100)

S_lang_cert = clamp(lang_score * 0.60 + cert_score * 0.40, 0, 100)
Trả: (S_lang_cert, {lang_details, cert_matched, cert_expired})
```

**Verify:** test JD không yêu cầu gì, test required lang không đạt, test cert hết hạn.

---

## Phase 8 — Penalty Calculator

**File:** `src/modules/scoring/application/scorers/penalty_calculator.py`

```
1. Missing must-have:
   missing = [s.canonical for s in jd.must_have_skills
              if s.canonical NOT IN proven_skills AND NOT IN declared_only]
   penalty_1 = min(len(missing) * PENALTY_PER_MISSING_MUST_HAVE,
                   PENALTY_MAX_MISSING_SKILLS)   # cap 30

2. Experience range:
   shortage = max(0, (jd.min_experience_months or 0)
                     - cv.total_months_of_experience
                     - EXP_RANGE_PENALTY_THRESHOLD_MONTHS)
   penalty_2 = min(shortage * PENALTY_PER_MONTH_BELOW_MIN_EXP,
                   PENALTY_MAX_EXP_RANGE)   # cap 15

3. Hard constraint violations (penalty):
   violations = []
   if jd.education_is_strict AND cv bậc < required → violations += ['education']  # thực tế đã knockout ở Phase 2
   for lang required AND cv không đạt min_level → violations += ['language: ...']
   # cert.required không có trong penalty — chỉ Phase 7 component
   penalty_3 = min(len(violations) * PENALTY_HARD_CONSTRAINT_VIOLATION, 30.0)

4. Red flags:
   penalty_4 = PENALTY_JOB_HOPPING if cv.job_hopping_detected else 0
   penalty_5 = PENALTY_EMPLOYMENT_GAP if cv.employment_gaps_months > 6 else 0
   ratio = cv.keyword_stuffing_ratio
   penalty_6 = (HEAVY if ratio > HEAVY_THRESHOLD else MILD if ratio > THRESHOLD else 0)

total = min(sum(all), PENALTY_MAX_TOTAL)   # cap 45
Trả: PenaltyDetail đầy đủ từng nguồn
```

**Verify:** test tổng vượt cap 45, test không có penalty, test hopping + missing.

---

## Phase 9 — Scoring Service (Aggregator)

**File:** `src/modules/scoring/application/scoring_service.py`

```python
def score(self, input_data: ScoringInput) -> ScoringResult:
    cv, jd = input_data.cv, input_data.jd

    disqualified, reasons = self._hard_filter.check(cv, jd)
    if disqualified:
        return ScoringResult(..., disqualified=True, disqualification_reasons=reasons)

    s_tech,   tech_detail   = self._tech_scorer.score(cv, jd)
    s_exp,    exp_detail    = self._exp_scorer.score(cv, jd)
    s_domain, domain_detail = self._domain_scorer.score(cv, jd)
    s_edu,    edu_detail    = self._edu_scorer.score(cv, jd)
    s_lang,   lang_detail   = self._lang_scorer.score(cv, jd)
    penalty                 = self._penalty_calc.calculate(cv, jd)

    w = jd.weights
    weighted_sum = (
        w.tech_skills      * s_tech   +
        w.experience_depth * s_exp    +
        w.domain_semantic  * s_domain +
        w.education        * s_edu    +
        w.language_cert    * s_lang
    )
    final_score = max(0.0, min(100.0, weighted_sum - min(penalty.total, PENALTY_MAX_TOTAL)))

    reasons = _build_reasons(...)  # ScoringReasons — 1 chuỗi / tiêu chí
    unevaluated = [d for d in exp_detail if d.used_fallback]

    return ScoringResult(
        final_score=round(final_score, 2),
        weighted_sum=round(weighted_sum, 2),
        component_scores=ComponentScores(s_tech, s_exp, s_domain, s_edu, s_lang),
        weights_used=jd.weights,
        penalty=penalty,
        reasons=reasons,
        has_unevaluated_items=bool(unevaluated),
        unevaluated_item_titles=[d.title for d in unevaluated],
    )
```

---

## Cấu trúc file cuối

```
src/modules/scoring/
├── di.py
├── domain/
│   ├── constants.py
│   ├── models.py
│   └── interfaces.py
└── application/
    ├── context_builder.py        # Phase 1
    ├── scoring_service.py        # Phase 9
    ├── cv_scoring_orchestrator.py
    └── scorers/
        ├── hard_filter.py        # Phase 2
        ├── tech_skills_scorer.py # Phase 3
        ├── exp_depth_scorer.py   # Phase 4
        ├── domain_scorer.py      # Phase 5 — rule-based, không vector
        ├── education_scorer.py   # Phase 6
        ├── lang_cert_scorer.py   # Phase 7
        └── penalty_calculator.py # Phase 8
```

**Persist:** `CvScoringOrchestrator` cập nhật `cvs.final_score`, `cvs.score` (serialize `ScoringResult`). Gọi từ `UploadAndExtractCvHandler._score_cv` sau `COMPLETED` (lỗi scoring không fail job extract).

---

## Thứ tự thực hiện

```
Phase 0a (JD Embedding update — schema v2)
Phase 0b (CV Embedding update — enriched fields)
      ↓
Phase 1 (Context Builder)
Phase 2 (Hard Filter)
      ↓
Phase 3  Phase 4  Phase 5  Phase 6  Phase 7   ← song song, không phụ thuộc nhau
                                                  Phase 5 không còn cần Phase 0
      ↓
Phase 8 (Penalty)
      ↓
Phase 9 (Aggregator)
```

Phase 0 không còn là hard prerequisite cho Phase 5. Có thể bắt đầu
implement scoring (Phase 1–9) song song với Phase 0.
