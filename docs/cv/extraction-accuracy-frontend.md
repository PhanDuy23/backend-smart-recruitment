# Frontend — tích hợp API độ chính xác extract CV

Repo monorepo (cùng thư mục cha `datn/`):

| Project | Path |
|---------|------|
| Backend | `backend-smart-recruitment/` |
| Frontend | `frontend-smart-recruitment/` (Vite, React 19, TanStack Router/Query, Axios) |

Tài liệu **dành cho UI**: endpoint, envelope response, cấu trúc `data` để map biểu đồ.  
Quy trình nghiệp vụ / methodology: [extraction-accuracy-evaluation.md](./extraction-accuracy-evaluation.md).

## Gắn vào codebase FE hiện tại

| Việc | Gợi ý file (trong `frontend-smart-recruitment/`) |
|------|--------------------------------------------------|
| Thêm URL constant | `src/shared/endpoints.ts` → `CV.EXTRACTION_ACCURACY`, `CV.EXTRACTION_ACCURACY_BY_SESSION` |
| Gọi HTTP | `src/infrastructure/services/cvApi.ts` (cùng pattern `cvApi.filter`) |
| Types | `src/domain/models/ExtractionAccuracy.ts` (hoặc cạnh `CV.ts`) |
| React Query key | `src/shared/queryKeys.ts` |
| Repository (nếu dùng layer) | `application/repositories` + `infrastructure/repositories` theo `CVRepository` |
| Route / màn | TanStack file route dưới `src/routes/_app/` — ví dụ tab trong phiên: `recruitment-sessions.tsx` hoặc route con `recruitment-sessions/$sessionId/extraction-accuracy` |
| MSW (dev) | `src/mocks/handlers.ts` nếu `VITE_APP_ENABLE_MSW` |

## Auth & base URL

- Base: `/api/v1`
- **Không bắt buộc JWT** (public, phục vụ dashboard DATN / demo). Vẫn chịu rate limit và CORS như API khác.
- Production: nên bật lại auth hoặc đặt sau API gateway nội bộ.

## Envelope chung

Mọi endpoint success trả:

```json
{
  "success": true,
  "data": { ... }
}
```

Frontend luôn đọc payload từ **`response.data`** (sau khi axios/fetch parse JSON).

## Endpoints

| Mục đích | Method | Path | Query |
|----------|--------|------|--------|
| Dashboard phiên (~30 CV) | `GET` | `/cvs/extraction-accuracy` | `recruitment_session_id` (bắt buộc), `months_tolerance` (tùy chọn, default `2`) |
| Chi tiết 1 CV | `GET` | `/cvs/{cvId}/extraction-accuracy` | `months_tolerance` (tùy chọn) |

**Lưu ý routing:** path tổng hợp là `/cvs/extraction-accuracy` (không có `{id}`), tránh nhầm với `/cvs/{id}`.

### Ví dụ gọi API

```ts
const sessionId = '...'; // recruitment_session_id đang mở
const res = await api.get('/cvs/extraction-accuracy', {
  params: { recruitment_session_id: sessionId, months_tolerance: 2 },
});
const payload = res.data.data; // envelope
```

## Response — dashboard phiên (`GET /cvs/extraction-accuracy`)

```ts
interface SessionExtractionAccuracy {
  recruitment_session_id: string;
  months_tolerance: number;
  cv_count: number;
  evaluated_count: number;      // CV có baseline + so sánh được
  with_baseline: number;
  overall: {
    mean_field_accuracy: number | null;
    mean_macro_entity_f1: number | null;
  } | null;
  dashboard: Dashboard | null;  // null nếu chưa có CV nào đánh giá được
  per_cv: CvAccuracyReport[]; // báo cáo đầy đủ từng CV
}

interface Dashboard {
  group_labels: Record<string, string>; // key: identity_contact | experience_time | ...
  identity_contact: { fields: AggregatedScalarField[] };
  experience_time: {
    fields: AggregatedScalarField[];
    work_fields: AggregatedWorkField[];
    work_entity_f1: number | null;
  };
  skills_education_cert_lang: {
    lists: Record<
      'skills' | 'projects' | 'certificates' | 'educations' | 'languages',
      AggregatedListSection
    >;
  };
  per_cv_summary: PerCvSummary[];
  per_cv_detail: CvAccuracyReport[];
}
```

### Field scalar gom phiên (cột biểu đồ)

```ts
interface AggregatedScalarField {
  field_id: string;       // vd: "candidate.email", "cv.total_months_of_experience"
  label: string;          // nhãn hiển thị tiếng Việt
  metric_type: 'exact' | 'date' | 'int_tolerance' | string;
  compared: number;
  matched: number;
  accuracy: number | null;
  exact_match_rate: number | null;
  tolerance_match_rate?: number | null;  // chỉ total_months
  mean_absolute_error?: number | null;
  per_cv: {
    cv_id: string;
    predicted: unknown;
    reference: unknown;
    match: boolean;
    exact_match?: boolean;
    tolerance_match?: boolean;
    absolute_error?: number;
  }[];
}
```

**Map biểu đồ gợi ý**

| UI | Nguồn `data` |
|----|----------------|
| KPI cards | `overall.mean_field_accuracy`, `overall.mean_macro_entity_f1`, `evaluated_count` / `cv_count` |
| Bar chart — định danh | `dashboard.identity_contact.fields` → trục X: `label`, Y: `accuracy` |
| Bar / dual bar — tháng KN | field `cv.total_months_of_experience` trong `dashboard.experience_time.fields` → `exact_match_rate` vs `tolerance_match_rate` |
| Bar — công ty / vị trí | `dashboard.experience_time.work_fields` → `pair_field_accuracy` |
| Bar / radar — danh sách | `dashboard.skills_education_cert_lang.lists.skills` (đổi key cho project, cert, …) → `mean_precision`, `mean_recall`, `mean_f1`, `mean_spurious_rate` |
| Bảng heatmap CV | `dashboard.per_cv_summary` |
| Drill-down CV | click `cv_id` → `GET /cvs/{cvId}/extraction-accuracy` hoặc tìm trong `per_cv` / `per_cv_detail` |

### Danh sách (skills, projects, …)

```ts
interface AggregatedListSection {
  label: string;
  cv_count: number;
  mean_precision: number;
  mean_recall: number;
  mean_f1: number;
  mean_spurious_rate: number; // tỷ lệ mục AI thừa / bịa
  per_cv: {
    cv_id: string;
    precision: number | null;
    recall: number | null;
    f1: number | null;
    spurious_rate: number | null;
    spurious_items: string[];
    missed_items: string[];
    ground_truth_count: number;
    predicted_count: number;
    matched_count: number;
  }[];
}
```

### Tóm tắt theo CV (heatmap / bảng)

```ts
interface PerCvSummary {
  cv_id: string;
  field_accuracy: number | null;
  macro_entity_f1: number | null;
  identity_contact_accuracy: number | null;
  experience_time_accuracy: number | null;
}
```

## Response — một CV (`GET /cvs/{id}/extraction-accuracy`)

```ts
interface CvAccuracyReport {
  cv_id: string;
  has_baseline: boolean;
  message?: string;           // khi has_baseline === false
  months_tolerance?: number;
  overall?: { field_accuracy; macro_entity_f1; fields_compared; fields_matched };
  field_groups?: {
    identity_contact: { label; fields: ScalarFieldRow[] };
    experience_time: { label; fields; work_experiences: { entity; field_stats } };
    skills_education_cert_lang: { label; list_set_metrics: Record<string, ListSetMetrics> };
  };
  scalar_fields?: unknown[];  // chi tiết legacy/debug
  sections?: unknown;         // entity F1 theo section
}
```

Khi `has_baseline === false`: không có `dashboard` / `overall` — hiển thị empty state (“CV chưa có snapshot extract; upload lại sau migration”).

## UI flows đề xuất

1. Trang nằm trong **phiên tuyển dụng** HR đang xem → đã có `recruitment_session_id`.
2. Nút **“Báo cáo độ chính xác extract”** → gọi dashboard API.
3. Filter `months_tolerance` (slider 0–12) → refetch.
4. Bảng CV: `per_cv_summary` + link sang chi tiết CV / màn sửa profile.
5. Tooltip spurious: `lists.*.per_cv[].spurious_items` / `missed_items`.

## Liên quan API khác (không trộn)

| Feature | Doc |
|---------|-----|
| Sửa profile (ground truth) | `PATCH /api/v1/cvs/{id}` — xem `docs/cv/` partial update |
| Scoring / ranking JD | [scoring-ranking-evaluation.md](./scoring-ranking-evaluation.md) — **API khác**, không dùng cho extract accuracy |

## OpenAPI

Sau khi backend chạy: `GET /openapi.json` → tag `cv-extraction-accuracy` để generate client types (optional).