# Phase 1 - Implementation Plan

## 1. Mục tiêu triển khai

Phase 1 xây dựng pipeline cơ bản để xử lý CV từ nhiều định dạng tài liệu.

Hướng triển khai chung:

```text
CV File
   ↓
Parser tương ứng với định dạng file
   ↓
Raw Text
   ↓
Basic Information Extraction
   ↓
Structured Candidate Profile
```

Các định dạng CV khác nhau sẽ có Parser riêng, nhưng sau khi chuyển thành Raw Text sẽ sử dụng chung một Extraction Pipeline.

```text
DOCX ──────────┐
               │
PDF ───────────┼──→ Raw Text → Extractors → Structured Profile
               │
Scanned CV ────┘
```

---

# 2. DOCX

## Công nghệ

Sử dụng:

```text
python-docx
```

Cài đặt:

```bash
pip install python-docx
```

## Mục đích

Đọc nội dung text từ CV định dạng `.docx`.

## Luồng xử lý

```text
CV.docx
   ↓
python-docx
   ↓
Đọc các paragraph
   ↓
Raw Text
```

## Module

```text
parsers/docx_parser.py
```

## Input

```text
Sample Resume.docx
```

## Output

```text
Nguyen Van A
Backend Developer
Email: nguyenvana@gmail.com
Phone: 0905123456
Skills: Python, FastAPI, AWS
```

DOCX Parser chỉ chịu trách nhiệm:

```text
DOCX → Raw Text
```

Không thực hiện việc xác định Email, Phone hoặc Skills.

---

# 3. PDF

## Công nghệ

Dự kiến sử dụng:

```text
PyMuPDF
```

Python package:

```text
pymupdf
```

Cài đặt:

```bash
pip install pymupdf
```

## Mục đích

Đọc text từ CV PDF có sẵn text layer.

## Luồng xử lý

```text
CV.pdf
   ↓
PyMuPDF
   ↓
Đọc từng page
   ↓
Raw Text
```

## Module

```text
parsers/pdf_parser.py
```

## Output

Output phải cùng dạng với DOCX Parser:

```text
Raw Text
```

Nhờ đó Extractor phía sau không cần biết CV ban đầu là DOCX hay PDF.

```text
DOCX → docx_parser.py ─┐
                       ├──→ Raw Text → Extractors
PDF  → pdf_parser.py ──┘
```

---

# 4. Scanned PDF / Image CV

CV scan khác với PDF thông thường.

Một PDF có thể chỉ chứa hình ảnh của CV và không có text layer.

Trong trường hợp đó:

```text
Scanned PDF / Image
        ↓
Normal Parser không lấy được text
        ↓
OCR
        ↓
Raw Text
```

OCR chưa phải phần triển khai chính của Phase 1.

Phần này sẽ được xử lý ở phase tiếp theo.

Nguyên tắc vẫn giữ:

```text
OCR → Raw Text → Existing Extractors
```

Không xây một Extraction Pipeline riêng cho OCR.

---

# 5. Email Extraction

## Công nghệ

Sử dụng:

```text
Python Regular Expression (re)
```

## Mục đích

Tìm Email trong Raw Text.

Ví dụ:

```text
Email: nguyenvana@gmail.com
```

Output:

```text
nguyenvana@gmail.com
```

## Module

```text
extractors/email_extractor.py
```

## Hướng xử lý

```text
Raw Text
   ↓
Regex Pattern
   ↓
Search
   ↓
Email
```

---

# 6. Phone Extraction

## Công nghệ

Sử dụng:

```text
Python Regular Expression (re)
```

## Mục đích

Tìm số điện thoại trong Raw Text.

Ví dụ:

```text
Phone: 0905123456
```

Output:

```text
0905123456
```

## Module

```text
extractors/phone_extractor.py
```

## Hướng xử lý

```text
Raw Text
   ↓
Regex Pattern
   ↓
Search
   ↓
Phone Number
```

---

# 7. Skill Extraction

## Phương pháp

Phase 1 sử dụng:

```text
Skill Dictionary
+
Rule Matching
```

Chưa sử dụng NLP/NER/LLM.

## Skill Dictionary

Danh sách skill được định nghĩa tại:

```text
config/skills.py
```

Ví dụ:

```python
SKILLS = [
    "python",
    "java",
    "javascript",
    "react",
    "fastapi",
    "postgresql",
    "docker",
    "kubernetes",
    "aws",
    "git"
]
```

## Module xử lý

```text
extractors/skill_extractor.py
```

## Luồng

```text
Raw Text
   ↓
Normalize Text
   ↓
Compare với Skill Dictionary
   ↓
Found Skills
```

Ví dụ Raw Text:

```text
Experienced with Python, FastAPI, PostgreSQL and AWS.
```

Output:

```json
[
  "python",
  "fastapi",
  "postgresql",
  "aws"
]
```

---

# 8. Structured Profile

Sau khi các Extractor chạy xong, kết quả được tổng hợp thành Structured Profile.

```text
Raw Text
   │
   ├──→ Email Extractor ──→ Email
   │
   ├──→ Phone Extractor ──→ Phone
   │
   └──→ Skill Extractor ──→ Skills
                │
                ↓
        Structured Profile
```

Output Phase 1:

```json
{
  "email": "nguyenvana@gmail.com",
  "phone": "0905123456",
  "skills": [
    "python",
    "fastapi",
    "postgresql",
    "aws"
  ]
}
```

---

# 9. Hướng triển khai theo thứ tự

Thực hiện lần lượt:

```text
1. DOCX Parser
       ↓
2. Test DOCX → Raw Text
       ↓
3. Email Extractor
       ↓
4. Phone Extractor
       ↓
5. Skill Dictionary
       ↓
6. Skill Extractor
       ↓
7. Integrate trong main.py
       ↓
8. Test Structured Profile
       ↓
9. Test với nhiều DOCX
       ↓
10. PDF Parser
       ↓
11. Reuse Existing Extractors
       ↓
12. Test PDF → Structured Profile
```

---

# 10. Technology Summary

| Chức năng | Hướng xử lý / Công nghệ |
|---|---|
| DOCX | `python-docx` |
| PDF | `PyMuPDF` |
| Scanned CV | OCR - phase sau |
| Email | Regex (`re`) |
| Phone | Regex (`re`) |
| Skills | Dictionary + Rule Matching |
| Output | Structured Profile |
| Advanced Extraction | Phase sau |
| NER | Phase sau |
| LLM | Phase sau |

---

# 11. Nguyên tắc triển khai

Phase 1 ưu tiên giải pháp đơn giản trước.

```text
Simple
   ↓
Working
   ↓
Test
   ↓
Evaluate
   ↓
Improve
```

Không sử dụng AI cho những bài toán có thể giải quyết hiệu quả bằng phương pháp đơn giản.

Ví dụ:

```text
Email → Regex
Phone → Regex
```

thay vì sử dụng LLM.

Đối với những thông tin phức tạp hơn như:

```text
Name
Company
Job Title
Experience
Education
```

sẽ được mở rộng bằng NLP / NER / Rules / LLM ở các phase tiếp theo.

---

# 12. Current Status

Hiện tại đang triển khai:

```text
Phase 1
└── DOCX
    ├── DOCX Parser
    ├── Email Extractor
    ├── Phone Extractor
    └── Skill Extractor
```

Các file hiện tại:

```text
parsers/
└── docx_parser.py

extractors/
├── email_extractor.py
├── phone_extractor.py
└── skill_extractor.py

config/
└── skills.py
```

Mục tiêu hiện tại:

```text
Sample Resume.docx
        ↓
Raw Text
        ↓
Email + Phone + Skills
        ↓
Structured Profile
```

Hoàn thành và kiểm thử DOCX trước khi chuyển sang PDF.