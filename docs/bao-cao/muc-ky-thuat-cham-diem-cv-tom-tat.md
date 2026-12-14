# Kỹ thuật chấm điểm CV (bản tóm tắt cho chương Kỹ thuật và công nghệ)

> **Dạng đoạn văn (copy vào báo cáo):** `muc-ky-thuat-cham-diem-cv-van-ban.md`  
> Bản đầy đủ: `chuong-ky-thuat-cong-nghe-cham-diem-cv.md`

## Mục tiêu

Hệ thống **xếp hạng CV** theo **Job Description (JD)** của phiên tuyển dụng, xuất điểm **0–100** và phân rã tiêu chí để HR đối chiếu nhanh. Không dùng riêng **cosine similarity embedding** làm điểm chính vì dễ dồn cục và không phân biệt kỹ năng **có bằng chứng** với **chỉ liệt kê từ khóa**.

## Tổng quan luồng

1. **Trích xuất:** đọc file → LLM (Gemini) sinh CV có cấu trúc → Python **enrichment** (thời gian làm việc, skill chuẩn hóa, `proven_skills`, red flags, …).
2. **Chiều sâu (tùy chọn):** LLM chấm từng mục kinh nghiệm/dự án (`depth_evaluation`: độ phức tạp, tác động, mức làm chủ, trích dẫn bằng chứng).
3. **Chấm điểm:** `ScoringService` (Python, **không** gọi LLM/embedding lúc chấm) so CV với JD → lưu `final_score` + `score` (JSON breakdown).
4. **Embedding (song song):** BGE-M3 + pgvector phục vụ **tìm kiếm semantic** (`jd_cv_similarity`), **tách biệt** khỏi điểm xếp hạng chính.

## Mô hình điểm (FinalScore)

Công thức tổng hợp có trọng số theo JD/level, trừ điểm phạt, chuẩn hóa 0–100:

$$\text{FinalScore} = \text{clamp}(\sum w_i S_i - P_{\text{penalty}},\ 0,\ 100)$$

| Thành phần | Ý nghĩa ngắn |
| :--- | :--- |
| $S_{\text{tech}}$ | Khớp `must_have` / `nice_to_have`; ưu tiên skill **proven** trong kinh nghiệm/dự án |
| $S_{\text{exp\_depth}}$ | Chiều sâu từ rubric LLM (đã lưu DB); tổng hợp top-3 và toàn bộ mục |
| $S_{\text{domain}}$ | Tỷ lệ khớp `domains` và `technical_focus` (rule-based) |
| $S_{\text{edu}}$ | Bậc/chuyên ngành/GPA so với JD; trọng số cao với Intern/Fresher |
| $S_{\text{lang\_cert}}$ | Ngoại ngữ bắt buộc/ưu tiên và chứng chỉ |
| $P_{\text{penalty}}$ | Thiếu must-have, thiếu kinh nghiệm tối thiểu, red flags (nhảy việc, gap, nhồi từ khóa), … |

**Hard filter:** một số điều kiện cứng (ví dụ học vấn `is_strict`) → điểm 0, không tính tiếp.

**Trọng số:** ưu tiên `JD.scoring_weights`, không thì preset theo `level` (Intern → Lead).

## Phân vai công nghệ

| Vai trò | Công nghệ |
| :--- | :--- |
| Trích xuất / depth | LLM Gemini + JSON Schema |
| Tính toán & chấm điểm | Python rule-based (`src/modules/scoring/`) |
| Lưu trữ | PostgreSQL (JSONB), `final_score` để sort |
| Vector | BGE-M3, pgvector — chỉ search/similarity |

## Kết quả và sử dụng

- API trả **điểm tổng** và **breakdown** (điểm từng tiêu chí, lý do tóm tắt).
- Chấm điểm chạy **sau khi extract xong**; lỗi chấm không làm hỏng CV đã lưu.

---

*Đoạn này đủ cho một mục nhỏ trong chương Kỹ thuật và công nghệ; chi tiết công thức và hằng số xem tài liệu đầy đủ và `docs/socring/rule scoring.md`.*