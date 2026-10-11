# Cấu trúc module extract CV

Code Phase 1 được tích hợp vào `src/modules/ai/extract/`:

| Vị trí | Trách nhiệm |
| --- | --- |
| `domain/cv_profile.py` | Dataclass kết quả CVProfile; giữ cấu trúc dữ liệu Phase 1, chưa phải ORM. |
| `domain/interfaces.py` | Interface đọc tệp và trích xuất thông tin. |
| `application/extract_cv.py` | Điều phối đọc tệp, trích xuất và gắn thông tin tệp; trả Result. |
| `infrastructure/parsers/` | Đọc PDF bằng PyMuPDF và DOCX bằng python-docx. |
| `infrastructure/extractors/` | Trích xuất email, điện thoại, skills bằng quy tắc hiện có. |
| `di.py` | Dishka nối interface với implementation và use case. |
| `scripts/extract_cv.py` | Chạy thử bằng dòng lệnh, hỗ trợ `--raw-text`. |
| `tests/fixtures/cv/` | Tệp CV mẫu. |
| `docs/ai/phase-1/` | Tài liệu gốc của Phase 1. |

Chạy từ thư mục gốc repository:

```powershell
uv sync
uv run python scripts/extract_cv.py
uv run python scripts/extract_cv.py "tests/fixtures/cv/Sample CV.docx" --raw-text
```

Module hiện trích xuất cơ bản họ tên, email, điện thoại, skills và nội dung các mục dự án, học vấn, chứng chỉ, kinh nghiệm làm việc theo tiêu đề tiếng Anh/Việt. Các mục nội dung được giữ dưới dạng văn bản, chưa tách sâu tên công ty, vị trí, trường, bằng cấp, ngày tháng hoặc từng dự án. Họ tên dùng nhãn rõ ràng hoặc quy tắc dòng đầu; đây là heuristics, cần kiểm tra kết quả. PDF nhiều cột có thể làm trộn văn bản và không nhận diện được các mục. Module chưa lưu DB hay cung cấp API upload. Parser và extractor hiện chạy đồng bộ, nên khi tích hợp API cần chạy tác vụ này ngoài event loop.

Kết quả chạy thử chỉ hiển thị `full_name`, `email`, `phone_number`, `skill`, `project`, `educations`, `certificate`, `work_experiences`. Trường chưa tìm được hiển thị `null` hoặc danh sách rỗng. Văn bản CV được in riêng khi thêm `--raw-text`; kết quả trong bộ nhớ vẫn giữ `extracted_text` đầy đủ.
