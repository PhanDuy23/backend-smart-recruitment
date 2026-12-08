# Schema `jd_match` mở rộng — 4 điểm + 4 content JD + 4 content CV

**Trạng thái:** đã triển khai (`JdCvMatchDTO.pairs`, `jd_cv_match_pairs.py`, gọi từ `SQLCvListRepository` khi sort `jd_cv_similarity`).

Mục tiêu: khi `POST /cvs/filter` sort `jd_cv_similarity`, ngoài `score` / `pair_count` tổng hợp, trả **đủ 4 cặp** với cosine từng cặp và **text đã embed** (`jd_embeddings.content`, `cv_embeddings.content`) để UI giải thích “vì sao khớp”.

Nguồn text: cột `content` đã lưu lúc embed (không đọc lại từ `CvDetailDTO` / `JobDescriptionModel`).

---

## 1. Bốn cặp cố định

| `pair` (enum) | JD `embedding_type` | CV `embedding_type` | Ghi chú CV content |
|---------------|---------------------|---------------------|-------------------|
| `description_profile` | `DESCRIPTION` | `PROFILE` | `chunk_index = 0` |
| `skills_skills` | `SKILLS` | `SKILLS` | `chunk_index = 0` |
| `requirements_experience` | `REQUIREMENTS` | `EXPERIENCE` | Chunk có **MAX** cosine với JD requirements |
| `requirements_project` | `REQUIREMENTS` | `PROJECT` | Chunk có **MAX** cosine (độc lập với experience) |

Cặp 3 và 4 **cùng** vector JD `REQUIREMENTS` → `jd_content` **có thể trùng** giữa hai phần tử (đúng yêu cầu “4 content JD”). CV thì khác (experience thắng vs project thắng).

---

## 2. JSON response (đề xuất)

Giữ field cũ để client không gãy. Thêm `pairs` (luôn **đúng 4 phần tử**, thứ tự cố định như bảng trên).

```json
{
  "jd_match": {
    "jd_id": "660e8400-e29b-41d4-a716-446655440002",
    "recruitment_session_id": "660e8400-e29b-41d4-a716-446655440001",
    "aggregate": "mean",
    "pair_count": 3,
    "score": 0.71,
    "pairs": [
      {
        "pair": "description_profile",
        "similarity": 0.82,
        "included_in_aggregate": true,
        "jd_content": "Vị trí: Backend Developer | Cấp bậc: Middle\nLĩnh vực: e-commerce\nMô tả: ...",
        "cv_content": "Vị trí: Senior Backend | Cấp bậc: Senior | KN: 96 tháng\n..."
      },
      {
        "pair": "skills_skills",
        "similarity": 0.75,
        "included_in_aggregate": true,
        "jd_content": "Kỹ năng yêu cầu: python, postgresql\nKỹ năng nên có: kubernetes",
        "cv_content": "Kỹ năng: python (60 tháng, proven), postgresql ..."
      },
      {
        "pair": "requirements_experience",
        "similarity": 0.68,
        "included_in_aggregate": true,
        "jd_content": "Kinh nghiệm: ...\nThời lượng: Tối thiểu 24 tháng ...",
        "cv_content": "Vị trí: Backend Engineer | Công ty: Tech Corp\nMô tả: ...",
        "cv_chunk_index": 1,
        "cv_source_id": "880e8400-e29b-41d4-a716-446655440010"
      },
      {
        "pair": "requirements_project",
        "similarity": null,
        "included_in_aggregate": false,
        "jd_content": "Kinh nghiệm: ...\nThời lượng: ...",
        "cv_content": null,
        "cv_chunk_index": null,
        "cv_source_id": null
      }
    ]
  }
}
```

### Quy ước field

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `pair` | enum string | Một trong 4 giá trị §1 |
| `similarity` | `number \| null` | `1 - cosine_distance`; `null` nếu thiếu vector một phía |
| `included_in_aggregate` | boolean | `true` iff cả JD và CV có vector cho cặp này (tương đương cặp đếm vào `pair_count` cũ) |
| `jd_content` | `string \| null` | `jd_embeddings.content` của chunk dùng trong cặp; `null` nếu không có embed JD |
| `cv_content` | `string \| null` | `cv_embeddings.content` của chunk dùng; MAX cặp = content chunk thắng |
| `cv_chunk_index` | `integer \| null` | Chỉ cặp experience/project; chunk thắng MAX |
| `cv_source_id` | `string (UUID) \| null` | Từ `cv_embeddings.metadata.source_id` nếu có |

`score` / `pair_count` / `aggregate`: **giữ công thức hiện tại** — chỉ lấy các cặp `included_in_aggregate = true`.

```text
mean: score = sum(similarity của cặp included) / pair_count
sum:  score = sum(similarity của cặp included)
pair_count = count(pairs where included_in_aggregate)
```

---

## 3. Pydantic (đề xuất code)

```python
from enum import StrEnum
from typing import Literal

class JdCvMatchPairKey(StrEnum):
    DESCRIPTION_PROFILE = 'description_profile'
    SKILLS_SKILLS = 'skills_skills'
    REQUIREMENTS_EXPERIENCE = 'requirements_experience'
    REQUIREMENTS_PROJECT = 'requirements_project'


class JdCvMatchPairDTO(ResponseDTO):
    pair: JdCvMatchPairKey
    similarity: float | None = None
    included_in_aggregate: bool = False
    jd_content: str | None = None
    cv_content: str | None = None
    cv_chunk_index: int | None = None
    cv_source_id: str | None = None


class JdCvMatchDTO(ResponseDTO):
    jd_id: str
    recruitment_session_id: str
    aggregate: Literal['mean', 'sum']
    pair_count: int
    score: float | None
    pairs: list[JdCvMatchPairDTO]  # len == 4, thứ tự cố định
```

Factory helper (tránh lệch thứ tự):

```python
PAIR_ORDER: tuple[JdCvMatchPairKey, ...] = (
    JdCvMatchPairKey.DESCRIPTION_PROFILE,
    JdCvMatchPairKey.SKILLS_SKILLS,
    JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE,
    JdCvMatchPairKey.REQUIREMENTS_PROJECT,
)
```

---

## 4. Map “4 content JD / 4 content CV”

| Index | `pair` | JD content lấy từ | CV content lấy từ |
|-------|--------|-------------------|-------------------|
| 1 | `description_profile` | JD `DESCRIPTION` chunk 0 | CV `PROFILE` chunk 0 |
| 2 | `skills_skills` | JD `SKILLS` chunk 0 | CV `SKILLS` chunk 0 |
| 3 | `requirements_experience` | JD `REQUIREMENTS` chunk 0 | CV `EXPERIENCE` chunk **argmax** similarity |
| 4 | `requirements_project` | JD `REQUIREMENTS` chunk 0 (cùng dòng DB cặp 3) | CV `PROJECT` chunk **argmax** similarity |

Nếu JD thiếu `REQUIREMENTS`: cặp 3–4 có `jd_content = null`, `similarity = null`, `included_in_aggregate = false`. Vẫn trả 4 object trong `pairs`.

Nếu CV không có chunk experience: cặp 3 `cv_content = null`; JD content vẫn trả nếu JD có requirements (để UI thấy “JD yêu cầu gì” dù CV không có vector).

---

## 5. Gợi ý triển khai query (PostgreSQL)

Sort list hiện chỉ trả `(cv_id, score, pair_count)`. Mở rộng:

**Cách A — Một query nặng (cùng trang):** mở rộng `_jd_cv_similarity_score_label` hoặc subquery sau sort:

- Outerjoin 4 nhánh lấy `jd_desc.content`, `jd_skills.content`, `jd_req.content` (1 lần).
- Profile/skills: outerjoin `cv_embeddings` cố định `chunk_index = 0` + select `content`.
- Experience/project: `DISTINCT ON (cv_id) ... ORDER BY similarity DESC` hoặc subquery `argmax` trả `(max_sim, chunk_index, content)` — có thể dùng window `ROW_NUMBER() PARTITION BY cv_id ORDER BY similarity DESC`.

**Cách B — Hai bước (dễ bảo trì):**

1. Giữ sort query như hiện tại → `cv_ids` trang.
2. Query riêng `WHERE cv_id IN (:ids) AND jd_id = :jd` join embeddings, assemble `pairs` trong Python (JD requirements content cache 1 lần cho session).

Với list `page_size = 20`, cách B thường đủ nhanh và dễ test.

---

## 6. Kích thước payload & tùy chọn

Mỗi `content` ≤ ~1800 ký tự × 8 ≈ **14k ký tự/CV** trong list — có thể nặng.

Tùy chọn request (phase sau):

| Query/body | Ý nghĩa |
|------------|---------|
| `jd_match_include_content=true` (mặc định `true` khi sort semantic) | Trả full `jd_content` / `cv_content` |
| `jd_match_content_max_chars=500` | Cắt excerpt cuối response (vẫn sort trên full vector DB) |

Hoặc chỉ trả `pairs` đầy đủ khi `expand=full`, summary chỉ `similarity` + `pair` (product decision).

---

## 7. Tương thích & docs

- Client cũ: đọc `score`, `pair_count` — không đổi.
- Client mới: duyệt `pairs` để UI “4 ô” JD↔CV.
- Cập nhật: [filter-api.md](../cv/filter-api.md), [06-cv-detail-json.md](../cv-v2/06-cv-detail-json.md) §4.10.

---

## 8. Tests

- `tests/cv/test_jd_cv_match_pairs.py` — ghép cặp, MAX chunk, aggregate.
- `tests/cv/test_jd_cv_match_dto.py` — `PAIR_ORDER`, JSON roundtrip `JdCvMatchDTO`.

Chạy: `uv run pytest tests/cv/test_jd_cv_match_pairs.py tests/cv/test_jd_cv_match_dto.py`

---

## 9. Không nằm trong scope schema này

- Giải thích LLM tự nhiên (“vì ứng viên có Python 5 năm…”).
- Điểm từng dimension trong `final_score` rule-based.
- `GET /cvs/{id}` vẫn có thể `jd_match: null` trừ khi product đổi sang luôn nhận `jd_id` / session để tính explain.