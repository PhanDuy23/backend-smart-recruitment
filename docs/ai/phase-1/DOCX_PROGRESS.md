# Báo cáo tiến độ Phase 1.1 — Xử lý CV DOCX

## 1. Mục tiêu và luồng xử lý

Đọc CV DOCX và trích xuất ba trường cơ bản: email, số điện thoại và kỹ năng.

```text
File DOCX → Parser → Văn bản thô (Raw Text)
                          ↓
                     Các Extractor
                          ↓
             Hồ sơ có cấu trúc (Structured Profile)
```

Parser chỉ lấy văn bản; các extractor nhận diện thông tin theo quy tắc. Chưa sử dụng mô hình AI, NER hoặc LLM trong bước này.

## 2. Chức năng đã triển khai

| Thành phần | Cách xử lý | Kết quả |
|---|---|---|
| Đọc DOCX | Dùng `python-docx` mở tài liệu, duyệt cấu trúc XML | Lấy văn bản từ đoạn văn, bảng, bảng lồng nhau, hộp văn bản, đầu trang và chân trang |
| Email | Regex tìm chuỗi có dạng `tên@tên-miền.đuôi` | Trả về email đầu tiên khớp mẫu; không yêu cầu nhãn `Email:` |
| Điện thoại | Regex tìm số Việt Nam bắt đầu bằng `0` hoặc `+84`, hoặc một số cách viết số Bắc Mỹ | Hỗ trợ dạng như `0905123456`, `+84 905 123 456`, `(333) 222 1111`; giữ nguyên cách viết |
| Kỹ năng | Chuyển văn bản thành chữ thường và so khớp chuỗi con với danh sách `SKILLS` | Trả về các kỹ năng có trong từ điển và xuất hiện trong CV |
| Tổng hợp kết quả | `main.py` gọi parser và ba extractor | Trả về dictionary gồm `email`, `phone`, `skills` và in ra terminal |

Regex là mẫu mô tả hình dạng chuỗi. Việc khớp mẫu không đồng nghĩa với xác minh email tồn tại, số điện thoại hợp lệ hoặc ứng viên thực sự thành thạo kỹ năng.

## 3. Kết quả với Sample Resume.docx

```python
{
    'email': 'Sample@gmail.com',
    'phone': '(333) 222 1111',
    'skills': ['python', 'postgresql', 'mysql']
}
```

- Email và điện thoại nằm trong bảng Word. Parser đã được bổ sung đọc bảng nên lấy được phần liên hệ này.
- Email được nhận diện vì khớp mẫu địa chỉ email.
- Điện thoại được nhận diện vì khớp mẫu số Bắc Mỹ có mã vùng trong ngoặc.
- Python, PostgreSQL và MySQL được lấy vì xuất hiện trong CV và có trong từ điển kỹ năng.
- Các kỹ năng khác như Tableau, Excel, Pandas, NumPy, Azure và Power BI chưa có trong từ điển nên chưa được lấy.

