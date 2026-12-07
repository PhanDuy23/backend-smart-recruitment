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
4. **Chấm điểm & Xếp hạng theo JD:**
   - Tính điểm từng tiêu chí cho tập CV ứng tuyển vào JD.
   - Tùy chọn dùng Cross-Encoder Reranker cho nhóm ứng viên dẫn đầu (Top-N) để tinh chỉnh thứ tự xếp hạng khi nhiều CV có điểm sát nhau.
   - Trả về danh sách xếp hạng giảm dần kèm điểm chi tiết, điểm mạnh/yếu và kỹ năng còn thiếu so với JD.

## 2. Phân công công cụ chấm điểm theo từng nhóm tiêu chí

### A. Code Python thuần + Rule-based / Heuristic (Ưu tiên cho logic & số học)
- **Không dùng LLM để cộng/trừ ngày tháng hay tính điểm số học thuần túy.**
- Dùng Python tính:
  - Số tháng làm việc từng mục (`duration_months`), tổng kinh nghiệm chính thức (`total_formal_exp_months`), tổng kinh nghiệm thực tập (`total_internship_months`), thời gian gắn bó trung bình (`avg_tenure_months`), khoảng trống nghề nghiệp.
  - Độ khớp kỹ năng `must_have` và `nice_to_have` qua tập `canonical` + từ điển đồng nghĩa (synonym mapping).
  - Hệ số xác thực kỹ năng: điểm cao hơn cho kỹ năng xuất hiện trong `proven_skills` / kinh nghiệm thực tế so với kỹ năng chỉ nằm ở `listed_skills`.
  - Điểm học vấn (`S_edu`), ngoại ngữ/chứng chỉ (`S_lang_cert`) theo quy tắc cấu hình và điểm phạt (`P_penalty`).

### B. Embedding Model + `pgvector` + Cross-Encoder Reranker (Cho độ tương đồng ngữ nghĩa)
- **Bi-Encoder + `pgvector`:** Truy xuất và tính độ tương đồng ngữ nghĩa giữa phần mô tả yêu cầu/nghiệp vụ của JD và phần kinh nghiệm/dự án của CV.
- **Cross-Encoder Reranker:** Đưa cặp `(JD_requirements_and_context, CV_experience_summary)` vào mô hình rerank cho nhóm ứng viên tiềm năng (ví dụ Top 50) để phân biệt sắc nét hơn mức độ liên quan thực sự.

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