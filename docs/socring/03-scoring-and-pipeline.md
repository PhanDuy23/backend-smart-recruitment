# Quy trình xử lý & Cách chấm điểm xếp hạng CV

## 1. Kiến trúc pipeline tổng thể (FastAPI + PostgreSQL/pgvector + S3 + React)
1. **Chuẩn hóa JD:**
   - Parse văn bản JD thành `jd_structured` (JSON).
   - Cho phép HR rà soát/chỉnh sửa các trường trọng yếu (`target_level`, `min_years`, `must_have`, `nice_to_have`, `scoring_weights`) trước khi chốt bộ tiêu chí chấm.
2. **Nạp & bóc tách CV bất đồng bộ:**
   - Lưu file CV (PDF/DOCX...) lên Object Storage (Amazon S3), tạo bản ghi trạng thái xử lý và đẩy tác vụ vào background queue/worker.
   - Trích xuất văn bản sạch từ tài liệu (giữ bố cục cột/mục rõ ràng).
   - Gọi LLM với Structured Outputs (JSON Schema) để trích xuất `cv_structured` và đánh giá sơ bộ các chỉ số chiều sâu kèm trích dẫn bằng chứng (`evidence_quote`) trước khi gán điểm thành phần.
   - Chạy bước tính toán thời gian, chuẩn hóa `canonical` skills và tính các chỉ số kiểm soát rủi ro bằng code Python thuần.
3. **Tạo Embedding & Lưu trữ:**
   - Sinh vector cho `experience_embedding` và `profile_embedding`, lưu vào PostgreSQL (`pgvector`) cùng dữ liệu `JSONB`.
4. **Chấm điểm & xếp hạng theo JD (đã triển khai):**
   - `FinalScore` rule-based trong `src/modules/scoring/` — xem `rule scoring.md`. Chạy tự động sau CV `COMPLETED`; lưu `cvs.final_score` + `cvs.score`.
   - Sort/list có thể dùng `final_score` hoặc **`jd_cv_similarity`** (embedding) — hai metric độc lập.
   - Cross-Encoder rerank cho Top-N: **chưa** gắn vào `FinalScore`; có thể bổ sung sau.
   - API: breakdown `GET /api/v1/cvs/{id}` (`score` JSONB); list `POST /api/v1/cvs/filter` và `GET /api/v1/recruitment-sessions/{identity}/cvs` chỉ `final_score` — [05-scoring-api.md](./05-scoring-api.md).

## 2. Phân công công cụ chấm điểm theo từng nhóm tiêu chí

### A. Code Python thuần + Rule-based / Heuristic (Ưu tiên cho logic & số học)
- **Không dùng LLM để cộng/trừ ngày tháng hay tính điểm số học thuần túy.**
- Dùng Python tính:
  - Số tháng làm việc từng mục (`duration_months`), tổng kinh nghiệm chính thức (`total_formal_exp_months`), tổng kinh nghiệm thực tập (`total_internship_months`), thời gian gắn bó trung bình (`avg_tenure_months`), khoảng trống nghề nghiệp.
  - Độ khớp kỹ năng `must_have` và `nice_to_have` qua tập `canonical` + từ điển đồng nghĩa (synonym mapping).
  - Hệ số xác thực kỹ năng: điểm cao hơn cho kỹ năng xuất hiện trong `proven_skills` / kinh nghiệm thực tế so với kỹ năng chỉ nằm ở `listed_skills`.
  - Điểm học vấn (`S_edu`), ngoại ngữ/chứng chỉ (`S_lang_cert`) theo quy tắc cấu hình và điểm phạt (`P_penalty`).

### B. Embedding Model + `pgvector` (Tìm kiếm / similarity — không vào `FinalScore`)
- **Bi-Encoder + `pgvector`:** Sort/filter `jd_cv_similarity`, semantic search CV — **không** dùng trong $S_{\text{domain}}$ hay công thức `FinalScore` hiện tại.
- **Cross-Encoder Reranker:** Chưa tích hợp production cho xếp hạng CV theo JD.

### C. LLM với Structured Outputs + Rubric + Evidence First (Cho chiều sâu kỹ thuật & tác động)
- Dùng LLM đánh giá các khía cạnh định tính như độ phức tạp kỹ thuật, mức độ làm chủ (`ownership`), quy mô/tác động thực tế và mức độ khớp level.
- **Bắt buộc Evidence-first:** Yêu cầu LLM trích dẫn bằng chứng/nhận xét cụ thể trước khi xuất điểm số theo thang rubric cố định nhằm giảm chấm điểm cảm tính hoặc thiếu nhất quán.

## 3. Công thức tổng hợp & Nguyên tắc xếp hạng
- Công thức tổng hợp có thể cấu hình trọng số theo từng JD/level và áp dụng điểm phạt:
  $$\text{FinalScore} = \text{clamp}\Big(w_{\text{tech}} S_{\text{tech}} + w_{\text{exp}} S_{\text{exp\_depth}} + w_{\text{dom}} S_{\text{domain}} + w_{\text{edu}} S_{\text{edu}} + w_{\text{lang}} S_{\text{lang\_cert}} - P_{\text{penalty}},\ 0,\ 100\Big)$$
- **Nguyên tắc phân loại cao:**
  - Ứng viên có kỹ năng thực chiến đúng trọng tâm và có số liệu/kết quả rõ ràng phải vượt trội rõ rệt so với ứng viên chỉ liệt kê từ khóa.
  - Thiếu `must_have` hoặc không đạt yêu cầu bắt buộc của JD phải bị trừ điểm/gắn cờ rõ ràng để không lọt top do trùng từ khóa phụ.
  - Kết quả trả về cho API/Frontend cần lưu cả `total_score`, `breakdown` từng tiêu chí, `matched_skills`, `missing_must_have_skills` và `highlights/red_flags` để phục vụ lọc, sắp xếp và giải thích cho người dùng.