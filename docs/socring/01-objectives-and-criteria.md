# Mục tiêu hệ thống & Bộ tiêu chí đánh giá ứng viên IT

## 1. Mục tiêu bài toán
- **Bài toán cốt lõi:** Xếp hạng tinh (Fine-grained Ranking) cho danh sách CV ứng tuyển cùng một Job Description (JD).
- **Vấn đề cần tránh:** Không chỉ dựa vào Cosine Similarity trên toàn bộ văn bản CV vs. JD, vì khi phần lớn CV đã có độ tương đồng cơ bản với JD, điểm vector tổng thể dễ dồn cục và không phân tách rõ năng lực thực tế với kỹ năng chỉ liệt kê suông ("keyword stuffing").
- **Mục tiêu đầu ra:**
  - Chấm điểm có tính phân hóa cao (thang điểm chuẩn hóa rõ ràng, kèm breakdown từng thành phần và bằng chứng trích dẫn từ CV).
  - Xếp hạng ứng viên từ cao xuống thấp sát với yêu cầu thực tế của JD và cấp bậc (level) tuyển dụng.
  - Hỗ trợ giải thích điểm số (Explainable Scoring) để nhà tuyển dụng kiểm chứng nhanh.

## 2. Nguyên tắc đọc nhanh CV (Human Screening Simulation)
Khi mô phỏng cách chuyên viên tuyển dụng IT đọc CV để thiết kế logic chấm điểm và trích xuất:
1. **Định vị nhanh (Header & Level):** Đối chiếu vị trí ứng tuyển, cấp bậc mục tiêu, tổng thời gian kinh nghiệm thực tế và trạng thái làm việc.
2. **Ma trận kỹ năng & Đối chứng ngữ cảnh:** So khớp các kỹ năng bắt buộc (`must_have`) và ưu tiên (`nice_to_have`) từ JD, đồng thời phân biệt kỹ năng chỉ liệt kê ở mục Skills với kỹ năng có xuất hiện trong kinh nghiệm/dự án thực tế.
3. **Kinh nghiệm gần nhất & Tác động:** Ưu tiên cao cho kinh nghiệm làm việc gần nhất, hành động kỹ thuật cụ thể (thiết kế, tối ưu, xử lý tải, hạ tầng) và số liệu định lượng (metrics).
4. **Tín hiệu rủi ro (Red Flags):** Nhảy việc liên tục trong thời gian ngắn, nhồi từ khóa không có bằng chứng thực tế, khoảng trống thời gian bất thường hoặc không khớp điều kiện bắt buộc của JD.

## 3. Phân tầng yếu tố đánh giá (6 đầu điểm + điểm phạt)
Không cộng điểm cứng nhắc cho mọi tiêu chí; tách thành các đầu điểm có trọng số và cơ chế phạt rủi ro:

1. **Kỹ năng chuyên môn ($S_{tech}$):** Mức độ khớp kỹ năng `must_have` và `nice_to_have` (sau chuẩn hóa từ đồng nghĩa), có hệ số xác thực ngữ cảnh (kỹ năng có minh chứng trong dự án/kinh nghiệm có trọng số cao hơn kỹ năng chỉ liệt kê ở mục kỹ năng).
2. **Kinh nghiệm & Chiều sâu ($S_{exp\_depth}$):** Kết hợp thâm niên phù hợp cấp bậc với chiều sâu kỹ thuật (kiến trúc, tối ưu hiệu năng, xử lý bất đồng bộ/tải cao, quy mô hệ thống/công ty, số liệu định lượng).
3. **Độ khớp Ngữ cảnh & Domain ($S_{domain}$):** Mức độ khớp `domains` và `technical_focus` có cấu trúc giữa JD và CV (`experience_stats`). **Triển khai:** rule-based trong `FinalScore`; embedding chỉ dùng metric riêng `jd_cv_similarity` (sort/search).
4. **Học vấn & Nền tảng ($S_{edu}$):** Chuyên ngành phù hợp (ưu tiên nhóm ngành CNTT/KTPM/KHMT), trình độ, GPA/thành tích. Trọng số cao ở `Intern`/`Fresher`, giảm mạnh ở `Middle`/`Senior`.
5. **Ngoại ngữ & Chứng chỉ ($S_{lang\_cert}$):** Mức độ đáp ứng ngoại ngữ (phân biệt mức bắt buộc giao tiếp/làm việc vs. đọc hiểu tài liệu/ưu tiên) và chứng chỉ chuyên môn có giá trị thực tế (phân biệt chứng chỉ uy tín ngành nghề với chứng chỉ khóa học phổ thông).
6. **Điểm phạt rủi ro ($P_{penalty}$):** Trừ điểm trực tiếp khi thiếu kỹ năng `must_have`, không đạt yêu cầu ngoại ngữ bắt buộc, hoặc có dấu hiệu nhảy việc dày đặc / nhồi nhét từ khóa.

## 4. Trọng số động (Dynamic Weighting) theo Level & JD
- **Intern / Fresher:** Tăng trọng số cho học vấn ($S_{edu}$), kỹ năng nền tảng ($S_{tech}$) và dự án/đồ án/thực tập; giảm yêu cầu thâm niên chính thức dài hạn.
- **Junior / Middle:** Cân bằng giữa kỹ năng thực chiến ($S_{tech}$), kinh nghiệm & chiều sâu ($S_{exp\_depth}$), và độ khớp domain ($S_{domain}$).
- **Senior / Tech Lead:** Đẩy mạnh trọng số cho chiều sâu kỹ thuật, kiến trúc, khả năng xử lý bài toán khó & tác động ($S_{exp\_depth}$) và độ khớp domain ($S_{domain}$); giảm trọng số học vấn ($S_{edu}$).
- **Chuẩn hóa khi JD thiếu tiêu chí phụ:** Nếu JD không yêu cầu ngoại ngữ hoặc chứng chỉ, component $S_{lang\_cert}$ dùng điểm neutral (`75`) thay vì phạt — xem preset và defaults trong [rule scoring.md](./rule%20scoring.md).

**Công thức & API:** [rule scoring.md](./rule%20scoring.md) · [05-scoring-api.md](./05-scoring-api.md) · module `src/modules/scoring/`.