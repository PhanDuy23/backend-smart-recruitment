# Scoring — API & Frontend Guide

> Tài liệu này mô tả các thay đổi API liên quan đến điểm chấm CV và hướng dẫn
> frontend map dữ liệu. Xem logic chấm điểm tại `rule scoring.md`.

---

## 1. Các trường mới trong CV response

### 1.1 `final_score` — Điểm tổng

| Trường | Kiểu | Mô tả |
|---|---|---|
| `final_score` | `number \| null` | Điểm tổng (0–100). `null` nếu CV chưa được chấm (vừa upload, đang xử lý, hoặc extraction thất bại). |

**Xuất hiện trong:**
- `GET /api/v1/cvs/{id}` → `CvDetailDTO`
- `POST /api/v1/cvs/filter` → mỗi item trong `data.items[]`
- `GET /api/v1/recruitment-sessions/{identity}/cvs` → mỗi item trong `data.items[]` (`SessionCvListItemDTO.final_score`)

---

### 1.2 `score` — Breakdown chi tiết (chỉ có ở CV detail)

Chỉ trả về ở `GET /api/v1/cvs/{id}`. Không có trong list endpoints.

```jsonc
{
  "final_score": 72.45,
  "score": {
    "cv_id": "uuid",
    "jd_id": "uuid",
    "final_score": 72.45,
    "weighted_sum": 79.30,
    "disqualified": false,
    "disqualification_reasons": [],
    "has_unevaluated_items": false,
    "unevaluated_item_titles": [],

    "component_scores": {
      "tech_skills": 85.20,
      "experience_depth": 68.00,
      "domain_semantic": 75.00,
      "education": 78.00,
      "language_cert": 75.00
    },

    "weights_used": {
      "tech_skills": 0.35,
      "experience_depth": 0.30,
      "domain_semantic": 0.20,
      "education": 0.10,
      "language_cert": 0.05
    },

    "penalty": {
      "missing_must_have_skills": ["golang"],
      "missing_must_have_penalty": 10.0,
      "exp_range_shortage_months": 3,
      "exp_range_penalty": 3.0,
      "hard_constraint_violations": [],
      "hard_constraint_penalty": 0.0,
      "job_hopping_penalty": 0.0,
      "employment_gap_penalty": 0.0,
      "keyword_stuffing_penalty": 0.0
    },

    "reasons": {
      "tech": "4/5 must-have proven, thiếu: golang. 2 nice-to-have khớp.",
      "exp": "avg top-3: 76.2, avg all: 68.4. Tất cả đã được đánh giá.",
      "domain": "1/2 domains khớp (thiếu: e-commerce). 3/3 technical focus khớp.",
      "edu": "bachelor đúng yêu cầu, đúng ngành kỹ thuật, GPA 3.5/4.0.",
      "lang_cert": "lang=100.0, cert=40.0 → 76.0",
      "penalty": "Thiếu golang (-10.0). Thiếu 3 tháng kinh nghiệm (-3.0)."
    }
  }
}
```

---

## 2. Sort theo điểm — `POST /api/v1/cvs/filter`

Thêm option `final_score` vào `sort.field`:

```jsonc
// Request body
{
  "recruitment_session_id": "uuid",
  "page": 1,
  "page_size": 20,
  "sort": {
    "field": "final_score",   // ← mới
    "order": "desc"
  }
}
```

**Hành vi:** CV chưa chấm điểm (`final_score = null`) luôn xếp **sau cùng** (NULLS LAST),
bất kể `order` là `asc` hay `desc`.

**Sort options đầy đủ:**
```
created_at | updated_at | total_months_of_experience | candidate_full_name | jd_cv_similarity | final_score
```

---

## 3. Hướng dẫn Frontend map

### 3.1 Hiển thị điểm trong list CV

```typescript
// Type
interface CvListItem {
  id: string;
  final_score: number | null;  // ← mới
  // ... các trường khác
}

// Component
function ScoreBadge({ score }: { score: number | null }) {
  if (score === null) return <span className="text-gray-400">Chưa chấm</span>;

  const color =
    score >= 80 ? 'text-green-600' :
    score >= 60 ? 'text-yellow-600' : 'text-red-600';

  return <span className={`font-semibold ${color}`}>{score.toFixed(1)}</span>;
}
```

---

### 3.2 Hiển thị breakdown trong CV detail

```typescript
// Types
interface ScoringReasons {
  tech: string;
  exp: string;
  domain: string;
  edu: string;
  lang_cert: string;
  penalty: string;
}

interface ComponentScores {
  tech_skills: number;
  experience_depth: number;
  domain_semantic: number;
  education: number;
  language_cert: number;
}

interface ScoringWeights {
  tech_skills: number;
  experience_depth: number;
  domain_semantic: number;
  education: number;
  language_cert: number;
}

interface PenaltyDetail {
  missing_must_have_skills: string[];
  missing_must_have_penalty: number;
  exp_range_shortage_months: number;
  exp_range_penalty: number;
  hard_constraint_violations: string[];
  hard_constraint_penalty: number;
  job_hopping_penalty: number;
  employment_gap_penalty: number;
  keyword_stuffing_penalty: number;
}

interface ScoreBreakdown {
  cv_id: string;
  jd_id: string;
  final_score: number;
  weighted_sum: number;
  disqualified: boolean;
  disqualification_reasons: string[];
  has_unevaluated_items: boolean;
  unevaluated_item_titles: string[];
  component_scores: ComponentScores;
  weights_used: ScoringWeights;
  penalty: PenaltyDetail;
  reasons: ScoringReasons;
}

interface CvDetail {
  id: string;
  final_score: number | null;  // ← mới
  score: ScoreBreakdown | null; // ← mới
  // ... các trường khác
}
```

---

### 3.3 Component breakdown gợi ý

```typescript
// Label mapping
const SCORE_LABELS: Record<keyof ComponentScores, string> = {
  tech_skills:       'Kỹ năng kỹ thuật',
  experience_depth:  'Chiều sâu kinh nghiệm',
  domain_semantic:   'Phù hợp domain',
  education:         'Học vấn',
  language_cert:     'Ngoại ngữ & Chứng chỉ',
};

// Tính điểm có trọng số cho từng tiêu chí
function weightedScore(
  scores: ComponentScores,
  weights: ScoringWeights,
  key: keyof ComponentScores
): number {
  return scores[key] * weights[key];
}

// Component hiển thị breakdown
function ScoreBreakdownPanel({ score }: { score: ScoreBreakdown }) {
  const keys = Object.keys(SCORE_LABELS) as (keyof ComponentScores)[];

  return (
    <div>
      {/* Điểm tổng */}
      <div className="text-2xl font-bold">
        {score.final_score.toFixed(1)} / 100
      </div>

      {/* Disqualified banner */}
      {score.disqualified && (
        <div className="bg-red-50 text-red-700 p-2">
          Không đạt điều kiện bắt buộc: {score.disqualification_reasons.join(', ')}
        </div>
      )}

      {/* Warning: chưa đánh giá chiều sâu */}
      {score.has_unevaluated_items && (
        <div className="bg-yellow-50 text-yellow-700 p-2">
          Điểm kinh nghiệm có thể chưa chính xác — {score.unevaluated_item_titles.join(', ')} chưa được đánh giá.
        </div>
      )}

      {/* Từng tiêu chí */}
      {keys.map(key => (
        <div key={key} className="flex items-start gap-3 py-2">
          <div className="w-40 text-sm text-gray-600">{SCORE_LABELS[key]}</div>
          <div className="flex-1">
            {/* Progress bar */}
            <div className="h-2 bg-gray-200 rounded">
              <div
                className="h-2 bg-blue-500 rounded"
                style={{ width: `${score.component_scores[key]}%` }}
              />
            </div>
            {/* Điểm raw và trọng số */}
            <div className="text-xs text-gray-500 mt-1">
              {score.component_scores[key].toFixed(1)} × {(score.weights_used[key] * 100).toFixed(0)}%
              {' = '}
              {weightedScore(score.component_scores, score.weights_used, key).toFixed(1)}
            </div>
            {/* Lý do */}
            <div className="text-xs text-gray-700 mt-1">
              {score.reasons[key as keyof ScoringReasons]}
            </div>
          </div>
        </div>
      ))}

      {/* Penalty */}
      {score.penalty.missing_must_have_penalty +
       score.penalty.exp_range_penalty +
       score.penalty.hard_constraint_penalty +
       score.penalty.job_hopping_penalty +
       score.penalty.employment_gap_penalty +
       score.penalty.keyword_stuffing_penalty > 0 && (
        <div className="bg-red-50 p-3 rounded text-sm">
          <div className="font-medium text-red-700">Điểm phạt</div>
          <div className="text-red-600 mt-1">{score.reasons.penalty}</div>
        </div>
      )}
    </div>
  );
}
```

---

### 3.4 Session CV list — `GET /api/v1/recruitment-sessions/{identity}/cvs`

```typescript
interface SessionCvItem {
  id: string;
  cv_id: string;
  full_name: string;
  final_score: number | null;  // ← mới
  // ... các trường khác
}
```

---

## 4. Lưu ý

- **Khi nào chấm:** `final_score` được tính **một lần** sau khi extraction hoàn tất (`processing_status = COMPLETED`), trong `UploadAndExtractCvHandler`. CV `failed`/`processing` **không** vào ranking chính thức (`final_score` bị xóa nếu còn điểm cũ). Trong lúc xử lý, giá trị là `null`. Có script `scripts/export_session_scoring_report.py --rescore` để tính lại theo JD hiện tại; **chưa có** API re-score khi HM sửa JD.
- **JD / session:** Thiếu `recruitment_session`, JD hoặc lỗi scoring → `final_score` vẫn `null`; pipeline extract **không** fail (chỉ log warning).
- **`jd_cv_similarity` ≠ `final_score`:** Sort field `jd_cv_similarity` dùng embedding; `final_score` là rule-based theo `rule scoring.md`.
- **`has_unevaluated_items`:** Một số work/project chưa có `depth_evaluation` → `experience_depth` dùng fallback; hiển thị warning (xem mẫu UI §3.3).
- **`disqualified`:** Hiện chỉ knockout `education.is_strict` + thiếu bậc. `final_score = 0`, breakdown tối giản; CV **vẫn** trong list/filter — dùng banner, không ẩn mặc định.
- **Thiếu must-have:** Vừa giảm `component_scores.tech_skills` vừa có thể có `penalty.missing_must_have_penalty` — đọc cả hai khi giải thích cho HR.
