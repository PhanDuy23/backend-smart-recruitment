# Phase 1 - CV Parsing & Basic Information Extraction

## 1. Mục tiêu

Phase 1 xây dựng pipeline cơ bản để hệ thống có thể đọc CV và chuyển nội dung CV từ dữ liệu không có cấu trúc thành dữ liệu ứng viên có cấu trúc.

Đây là bước nền tảng cho các chức năng AI, tìm kiếm và matching ứng viên ở các phase sau.

---

## 2. Bài toán

CV của ứng viên được lưu dưới dạng tài liệu như DOCX hoặc PDF.

Nội dung CV ban đầu chỉ là văn bản không có cấu trúc rõ ràng đối với hệ thống.

Ví dụ:

```text
Nguyen Van A
Backend Developer

Email: nguyenvana@gmail.com
Phone: 0905123456

Skills:
Python
FastAPI
PostgreSQL
AWS
```

Hệ thống cần đọc CV và xác định được các thông tin cần thiết của ứng viên.

Ví dụ kết quả:

```json
{
  "email": "nguyenvana@gmail.com",
  "phone": "0905123456",
  "skills": [
    "Python",
    "FastAPI",
    "PostgreSQL",
    "AWS"
  ]
}
```

---

## 3. Luồng nghiệp vụ

Luồng xử lý chính của Phase 1:

```text
CV của ứng viên
        ↓
Đọc nội dung file
        ↓
Raw Text
        ↓
Trích xuất thông tin
        ↓
Structured Candidate Profile
```

Trong đó:

### Bước 1 - Nhận CV

Input là CV của ứng viên.

Phase 1 tập trung trước vào CV có nội dung text bình thường.

Các định dạng mục tiêu:

- DOCX
- PDF

Hiện tại bắt đầu với DOCX trước.

---

### Bước 2 - Đọc nội dung CV

Hệ thống đọc nội dung bên trong file CV và chuyển thành Raw Text.

Đối với DOCX:

```text
DOCX
  ↓
python-docx
  ↓
Raw Text
```

Ví dụ Raw Text:

```text
Nguyen Van A
Backend Developer
Email: nguyenvana@gmail.com
Phone: 0905123456
Skills: Python, FastAPI, PostgreSQL, AWS
```

Ở bước này hệ thống chỉ lấy nội dung văn bản.

Hệ thống chưa xác định đâu là Email, Phone hay Skill.

---

### Bước 3 - Trích xuất thông tin

Raw Text sau đó được phân tích để lấy các thông tin cần thiết.

Trong phiên bản cơ bản của Phase 1:

```text
Raw Text
   ↓
   ├── Email
   ├── Phone
   └── Skills
```

Phương pháp:

```text
Email  → Regex
Phone  → Regex
Skills → Skill Dictionary / Rule Matching
```

---

### Bước 4 - Tạo Structured Profile

Các thông tin tìm được được tổng hợp thành dữ liệu có cấu trúc.

Ví dụ:

```json
{
  "email": "nguyenvana@gmail.com",
  "phone": "0905123456",
  "skills": [
    "Python",
    "FastAPI",
    "PostgreSQL",
    "AWS"
  ]
}
```

Structured Profile này sẽ là dữ liệu đầu vào cho các chức năng nâng cao ở những phase sau.

---

## 4. Phạm vi Phase 1

Phase 1 tập trung vào:

- Đọc CV DOCX
- Đọc CV PDF dạng text
- Chuyển CV thành Raw Text
- Extract Email
- Extract Phone
- Extract Skills
- Tạo Structured Profile
- Kiểm thử pipeline với nhiều CV mẫu

---

## 5. Ngoài phạm vi Phase 1

Phase 1 chưa xử lý:

- OCR cho CV scan
- NER
- LLM
- Advanced AI Extraction
- Database
- FastAPI
- Frontend
- Embedding
- Qdrant
- Semantic Search
- CV-JD Matching
- Candidate Ranking

Các chức năng này được triển khai ở các phase sau.

---

## 6. Kết quả mong muốn

Kết thúc Phase 1, hệ thống phải thực hiện được:

```text
CV
 ↓
Read Document
 ↓
Raw Text
 ↓
Basic Information Extraction
 ↓
Structured Candidate Profile
```

Ví dụ:

```text
Input:
Sample Resume.docx

        ↓

Output:

Email:
nguyenvana@gmail.com

Phone:
0905123456

Skills:
Python
FastAPI
PostgreSQL
AWS
```

Phase 1 được xem là nền tảng để tiếp tục phát triển các phương pháp Information Extraction nâng cao trong các phase tiếp theo.