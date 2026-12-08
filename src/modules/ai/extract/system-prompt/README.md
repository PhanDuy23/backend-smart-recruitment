# System Prompt — Extract CV (dev notes)

File `system prompt cv.md` cùng folder là **prompt thuần** gửi trực tiếp vào
`systemInstruction` của Gemini. File này giữ lại ghi chú cho dev — KHÔNG gửi lên API.

## Cách nạp

`gemini_extractor.py` đọc file `.md` một lần (lru_cache) và truyền vào payload:

```python
systemInstruction: {'parts': [{'text': _load_system_prompt()}]}
```

Cấu trúc output được enforce song song bởi:
- `responseMimeType: application/json`
- `responseJsonSchema: _response_json_schema()` (từ `application/services/cv_extraction.py`; `response_schema()` trong `gemini_schema.py` giữ cho tham chiếu/validate)

Prompt chỉ là lớp hướng dẫn ngữ nghĩa; schema cứng do API đảm bảo.

## Điểm khác so với schema cũ

| Thay đổi | Chi tiết |
|----------|----------|
| `skills[]` bỏ `skill_type` | Backend tự phân loại qua `skill_synonyms.json` |
| `skills[]` phẳng hóa | `{ name, months_of_experience }` thay cho nested |
| `languages[]` bỏ nested `language: { name, code }` | Backend tra `language_synonyms.json` |
| `expected_salary` / `currency` / `available_from` đã xóa | Không còn trong GeminiCVSchema |
| `technical_focus` thêm enum Data domain | `data_analysis`, `data_visualization`, `etl_pipeline`, `ml_modeling`, `data_engineering` |
| `languages[].proficiency` có mapping table | Tránh chuỗi tự do ("conversational") |
| `work_experiences` thêm `domains` + `technical_focus` | Khớp cột JSONB trong migration; fallback `["Other"]` |
| `work_experiences` bao gồm internship | `INTERNSHIP` SCREAMING_CASE; `is_current=true` → `end_date=null` |
| `educations[].degree` lowercase enum | `none`/`college`/`bachelor`/`master`/`phd` |
| `educations[].gpa` là number | Không trả "3.38/4.0" |
| `educations` thêm `gpa_scale` | LLM chỉ điền khi CV ghi rõ scale; `null` → Python fallback heuristic (≤4 → 4.0, ≤10 → 10.0, ≤100 → 100.0; vùng ≤4.0 mơ hồ → flag `needs_review`) |
| `skills_used` siết "clearly implied" | Chỉ nhận kỹ năng nêu đích danh; generic wording bị cấm — tránh thổi phồng proven_skills |

## Python fallback `gpa_scale`

```python
if gpa_scale is not None:
    return gpa_scale
if gpa is None:
    return None
if 2.5 < gpa <= 4.0:
    return 4.0   # needs_review — vùng mơ hồ (3.5 có thể là thang 4 hoặc thang 10)
if gpa <= 10.0:
    return 10.0
if gpa <= 100.0:
    return 100.0
return None
```

## Lưu ý deploy

File `.md` phải được copy vào Docker image (kiểm tra `.dockerignore` không loại `src/**/*.md`).
