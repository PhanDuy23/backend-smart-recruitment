# JD Module v2 — Tài liệu

Phiên bản mới của module Job Description, áp dụng schema chuẩn hóa phục vụ semantic search v2.

## Thay đổi so với v1

| Hạng mục | V1 | V2 |
|---|---|---|
| Skills | Flat `string[]` | Phân tầng `must_have_skills` / `nice_to_have_skills` với `canonical` và `proficiency` |
| Workplace | Trường flat `employment_type`, `work_mode`, `work_location` | Nhóm object `workplace` |
| Experience | Chỉ `min_experience_months` | `experience_range.min` + `experience_range.max` |
| Education / Language / Cert | Không có | Thêm cột JSONB `education`, `languages`, `certifications` |
| Scoring weights | Không có | `scoring_weights` JSONB — cấu hình trọng số chấm điểm cho từng JD |
| Domains / Technical focus | Không có | `domains[]`, `technical_focus[]` |
| Parse status | Không có | `parse_status`: PENDING → PARSED → VERIFIED_BY_HR / FAILED |
| complete/approve/reject | 3 endpoint riêng | Gộp 1 endpoint `PATCH /{id}/status` |
| Embedding JD | Trigger tự động (v1) | Embed nền khi HM **submit** JD cho HR — phục vụ search / `jd_cv_similarity`, **không** nhập `FinalScore` |
| Chấm CV theo JD | — | `scoring_weights` + JD criteria; `FinalScore` rule-based (`src/modules/scoring/`) sau CV extract |

## Cấu trúc tài liệu

```
docs/jd-v2/
├── README.md                  ← file này
├── hm-api.md                  ← API dành cho Hiring Manager
├── hr-api.md                  ← API dành cho HR Manager
└── schemas.md                 ← Request/Response schema chi tiết
```

## URL prefix

| Role | Prefix |
|---|---|
| Hiring Manager | `/api/v1/hiring-manager/jds` |
| HR Manager | `/api/v1/hr-manager/jds` |

## Luồng trạng thái JD

```
DRAFT
  │
  │  HM submit
  ▼
PENDING_COMPLETION
  │
  ├─ HR update_recruitment_info (phúc lợi, liên lạc)
  │
  ├─ PATCH /status { status: "COMPLETED" }
  │    ▼
  │  COMPLETED
  │    │
  │    ├─ PATCH /status { status: "APPROVED" }   → APPROVED ✓
  │    └─ PATCH /status { status: "REJECTED" }   → REJECTED ✗
  │
  └─ PATCH /status { status: "REJECTED" }         → REJECTED ✗
  └─ PATCH /status { status: "REQUESTED_CHANGES" }
       ▼
     REQUESTED_CHANGES
       │
       │  HM chỉnh sửa + submit lại
       ▼
     PENDING_COMPLETION (vòng lặp)
```
