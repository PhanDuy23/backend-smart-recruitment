# Đặc tả Logic Chấm Điểm Đa Tiêu Chí (`FinalScore`)

Công thức tổng quát:

$$\text{FinalScore} = \text{clamp}\Big(w_{\text{tech}} S_{\text{tech}} + w_{\text{exp}} S_{\text{exp\_depth}} + w_{\text{dom}} S_{\text{domain}} + w_{\text{edu}} S_{\text{edu}} + w_{\text{lang}} S_{\text{lang\_cert}} - P_{\text{penalty}},\; 0,\; 100\Big)$$

---

## 1. Ràng buộc chung & Nguyên tắc phân tầng

* **Phạm vi điểm thành phần ($S_{\text{tech}}, S_{\text{exp\_depth}}, S_{\text{domain}}, S_{\text{edu}}, S_{\text{lang\_cert}}$):** Chuẩn hóa về khoảng $[0, 100]$ trước khi nhân trọng số.
* **Trọng số ($w_i$):** $w_{\text{tech}} + w_{\text{exp}} + w_{\text{dom}} + w_{\text{edu}} + w_{\text{lang}} = 1.0$. Không để LLM tự sinh trọng số động cho từng CV; lấy theo cấu hình `scoring_weights` của JD (hoặc preset theo `level`).
* **Ranh giới xử lý:**
  * **Code Python:** Đối chiếu `canonical`, tính thâm niên/thời gian dùng kỹ năng (`proven_skills`), kiểm tra `experience_range`, `education`, `languages`, `certifications`, tính điểm phạt $P_{\text{penalty}}$ và công thức cuối.
  * **Embedding / Reranker (`pgvector` + Cross-Encoder):** Đo độ tương đồng ngữ nghĩa domain / bài toán / mô tả kinh nghiệm & dự án với JD.
  * **LLM-as-a-Judge:** Chỉ chấm chiều sâu thực thi (`technical_complexity_score`, `impact_score`, `ownership_level`, `evidence_quote`) trên từng kinh nghiệm/dự án.

---

## 2. Chi tiết cách chấm từng thành phần

### A. $S_{\text{tech}}$ — Độ khớp kỹ năng kỹ thuật (Thang $0 \text{–} 100$)
Mục tiêu là phân biệt ứng viên **thực sự dùng kỹ năng trong công việc/dự án** với ứng viên chỉ liệt kê từ khóa ở mục Skills.

* **Phân loại bằng chứng kỹ năng ở Python:**
  1. **Proven (Có bằng chứng thực tế):** `canonical` xuất hiện trong `proven_skills` (từ `work_experiences` hoặc `projects`) và có `total_months_used > 0` / số lần xuất hiện thực tế.
  2. **Declared-only (Chỉ khai báo):** Có trong `skills[]` nhưng không có trong `work_experiences[]` hay `projects[]` $\rightarrow$ chỉ cho điểm rất thấp (ví dụ hệ số `0.25–0.35`) để chống nhồi từ khóa.
  3. **Missing (Không có):** Không xuất hiện ở cả hai.
* **Cách tính điểm:**
  * Chia thành **nhóm `must_have_skills`** (trọng số cao hơn, ví dụ `0.75–0.85` trong $S_{\text{tech}}$) và **`nice_to_have_skills`** (phần còn lại, ví dụ `0.15–0.25`, có thể cộng thưởng tối đa).
  * Với từng kỹ năng `must_have`, chấm theo mức đáp ứng `min_proficiency` (`basic` < `working` < `strong`) kết hợp thời gian sử dụng thực tế (`months_used`), tránh cộng điểm vô hạn khi vượt mốc (dùng hàm bão hòa/log hoặc cap theo mốc kinh nghiệm của level).
  * Với `nice_to_have`, mỗi kỹ năng khớp có bằng chứng cộng thêm điểm theo tỷ trọng nhóm này, không để lấn át thiếu `must_have`.
* **Ràng buộc & Phạm vi:** $S_{\text{tech}} \in [0, 100]$. Nếu JD không cấu hình kỹ năng nào, trả điểm trung lập (ví dụ `70.0` hoặc `100.0` tùy rule hệ thống).

---

### B. $S_{\text{exp\_depth}}$ — Chiều sâu kinh nghiệm & năng lực thực thi (Thang $0 \text{–} 100$)
Đây là tiêu chí tạo độ phân hóa mạnh nhất giữa người làm surface/CRUD và người giải quyết bài toán phức tạp có tác động thật.

* **Nguồn dữ liệu:** Kết quả `depth_evaluation` từ request đánh giá riêng theo rubric (trên `work_experiences` và `projects`), kết hợp đối chiếu với `experience_range` (`min_experience_months`, `max_experience_months`) của JD.
* **Phân loại & thang điểm rubric (ví dụ thang `1–5` cho độ phức tạp và tác động, chuẩn hóa về `0–100`):**
  * **Độ phức tạp kỹ thuật (`technical_complexity_score`, `1–5`):** 1 = thao tác cơ bản/CRUD đơn giản; 2–3 = dịch vụ chuẩn, tối ưu truy vấn/API/hàng đợi ở mức vừa; 4–5 = hệ thống phân tán, tải cao, kiến trúc phức tạp, bài toán khó.
  * **Mức độ tác động (`impact_score`, `1–5`):** Có số liệu định lượng rõ ràng, cải thiện hiệu năng/chi phí/độ ổn định/doanh thu sẽ cao hơn mô tả chung chung không số liệu.
  * **Mức độ làm chủ (`ownership_level`):** `Executor` < `Contributor` / `Core Contributor` < `Feature Owner` / `Owner` < `Tech Lead` / `Architect` (quy đổi sang hệ số/điểm tương ứng).
* **Cách tính điểm:**
  * Chấm từng `work_experience` và `project` (ưu tiên `work_experiences` hơn `projects` nếu cùng độ sâu, hoặc lấy trung bình có trọng số / kết hợp điểm cao nhất + trung bình top items để không bị kéo tụt oan bởi 1 dự án nhỏ đầu đời).
  * Quy đổi điểm trung bình rubric về thang `0–100` (ví dụ điểm trung bình `3.5 / 5.0` $\rightarrow$ `70.0` điểm).
  * **Ràng buộc thâm niên (`experience_range`):** Nếu ứng viên thiếu hụt nghiêm trọng so với `min_experience_months` của JD (ví dụ dưới `70–80%` mức tối thiểu), có thể áp hệ số giảm nhẹ trên $S_{\text{exp\_depth}}$ (hoặc đẩy sang xử lý ở $P_{\text{penalty}}$ để tránh trừ hai lần).
* **Phạm vi:** $S_{\text{exp\_depth}} \in [0, 100]$.

---

### C. $S_{\text{domain}}$ — Độ phù hợp domain & ngữ cảnh kỹ thuật (Thang $0 \text{–} 100$)
Đo mức độ tương đồng giữa bối cảnh kinh doanh (`domains`) và trọng tâm kỹ thuật (`technical_focus`) của CV với JD.

* **Cách tính điểm (kết hợp rule khớp nhãn + semantic similarity):**
  * **Khớp `domains`:** So khớp danh sách `domains` từ `experience_stats` / `work_experiences` / `projects` với `jd.domains`. Khớp đúng domain mục tiêu (ví dụ `Fintech`) đạt điểm cao; nếu không khớp domain trực tiếp nhưng có domain liên quan hoặc ngữ cảnh gần, dùng điểm tương đồng ngữ nghĩa (embedding/reranker) thay vì cho `0` tuyệt đối.
  * **Khớp `technical_focus`:** So khớp tập `technical_focus` (`api_design`, `database_optimization`, `distributed_systems`, `message_queue`, `cloud_infrastructure`,...) của CV với `jd.technical_focus`.
  * **Điểm ngữ nghĩa (Embedding + Reranker):** So sánh đoạn mô tả trách nhiệm/thành tựu/dự án của ứng viên với mô tả/yêu cầu của JD để bắt được ngữ cảnh tương đồng dù dùng từ ngữ khác nhau.
  * Công thức tổ hợp gợi ý:
    $$S_{\text{domain}} = 100 \cdot \big(0.45 \cdot \text{domain\_match} + 0.30 \cdot \text{focus\_match} + 0.25 \cdot \text{semantic\_sim}\big)$$
    (trong đó `semantic_sim` chuẩn hóa từ cosine/reranker score về $[0, 1]$).
* **Ràng buộc & Phạm vi:** $S_{\text{domain}} \in [0, 100]$. Nếu JD không chỉ định `domains` và `technical_focus`, trả điểm mặc định hợp lý (ví dụ `75.0`).

---

### D. $S_{\text{edu}}$ — Học vấn (Thang $0 \text{–} 100$)
Đánh giá trình độ học vấn (`degree`), chuyên ngành (`field_of_study` / `is_tech_major`) và điểm trung bình (`gpa` trên thang `gpa_scale`) so với `jd.education`.

* **Phân loại & cách tính điểm:**
  * Lấy bằng cấp cao nhất/phù hợp nhất trong `educations[]` (theo thứ tự bậc: `none` < `college` < `bachelor` < `master` < `phd`).
  * **So với `required_degree`:**
    * Đạt đúng bậc yêu cầu: mức điểm nền tốt (ví dụ `75–80`).
    * Cao hơn bậc yêu cầu (ví dụ JD yêu cầu `bachelor`, ứng viên có `master`): cộng thêm nhẹ (ví dụ `85–90`), tránh đẩy lên tối đa chỉ vì bằng cấp.
    * Thấp hơn bậc yêu cầu: cho điểm thấp hơn (ví dụ `40–55` nếu `is_strict = false`; nếu `is_strict = true` thì kết hợp xử lý ở $P_{\text{penalty}}$ hoặc gắn cờ không đạt điều kiện cứng).
  * **Chuyên ngành & GPA (cộng/trừ tinh chỉnh nhỏ):**
    * Đúng chuyên ngành kỹ thuật/ưu tiên (`preferred_majors` hoặc `is_tech_major = true`): cộng thêm phần điểm ngành (ví dụ `+10`).
    * GPA chuẩn hóa theo `gpa_scale` (ví dụ `gpa / gpa_scale` đưa về thang `4.0` hoặc `10.0`): GPA tốt có thể cộng thêm tối đa `5–10` điểm trong $S_{\text{edu}}$, không để GPA lấn át kinh nghiệm làm việc thực tế.
* **Ràng buộc & Phạm vi:** $S_{\text{edu}} \in [0, 100]$.

---

### E. $S_{\text{lang\_cert}}$ — Ngoại ngữ & Chứng chỉ (Thang $0 \text{–} 100$)
Đánh giá mức độ đáp ứng yêu cầu ngoại ngữ (`jd.languages`) và chứng chỉ (`jd.certifications`) cùng độ uy tín chứng chỉ (`credibility_tier`).

* **Phân loại & cách tính điểm:**
  * **Ngoại ngữ (`languages`):** Ánh xạ `proficiency` của ứng viên (và/hoặc chứng chỉ ngoại ngữ như TOEIC/IELTS nếu có quy đổi) lên thang chuẩn để so với `min_level` và `requirement_type` (`required`, `preferred_communication`, `preferred_reading`, `none`) của JD.
    * Nếu JD có ngoại ngữ `required` mà ứng viên không đạt: cho điểm thấp ở phần ngoại ngữ và có thể tạo cờ cảnh báo / phạt nhẹ ở $P_{\text{penalty}}$.
    * Nếu JD chỉ để `preferred_reading` / `preferred_communication` mà ứng viên đạt hoặc vượt: cộng điểm tương ứng; nếu không có chứng chỉ/không ghi ngoại ngữ thì vẫn cho điểm cơ sở hợp lý (không phạt nặng).
  * **Chứng chỉ (`certificates`):**
    * Khớp với `certifications.required` hoặc `certifications.preferred` của JD: cộng điểm rõ rệt.
    * Có chứng chỉ uy tín trong ngành (`credibility_tier` cao, ví dụ chứng chỉ cloud/kỹ thuật chính hãng còn hạn): cộng thưởng mức vừa phải, có tính đến `expiration_date` (chứng chỉ hết hạn tính thấp hơn chứng chỉ còn hiệu lực).
* **Ràng buộc & Phạm vi:** $S_{\text{lang\_cert}} \in [0, 100]$. Nếu JD không yêu cầu cả ngoại ngữ lẫn chứng chỉ, có thể cho điểm mặc định (ví dụ `75.0` hoặc `80.0`) để không làm méo điểm tổng của ứng viên.

---

### F. $P_{\text{penalty}}$ — Điểm phạt rủi ro & vi phạm điều kiện (Thang $\ge 0$, tính trên tổng điểm trước `clamp`)
Khác với các thành phần $S_i$ (được nhân với trọng số $w_i$), $P_{\text{penalty}}$ là **điểm trừ trực tiếp** sau khi tính tổng có trọng số nhằm xử lý các rủi ro thực tế hoặc điều kiện bắt buộc không đạt.

* **Các nguồn tạo penalty (tính bằng code Python):**
  1. **Thiếu `must_have_skills`:** Thiếu 1 kỹ năng bắt buộc trừ một mức cố định hoặc theo tỷ lệ (ví dụ `8–15` điểm/kỹ năng, có trần phạt để tránh âm quá sâu). *Lưu ý:* Tránh phạt nặng nếu kỹ năng chỉ nằm ở dạng liệt kê "hoặc" không rõ ràng trong JD.
  2. **Lệch `experience_range`:** Dưới `min_experience_months` đáng kể (ví dụ thiếu hơn 6–12 tháng so với mức tối thiểu) $\rightarrow$ trừ điểm tương ứng mức thiếu hụt; vượt quá `max_experience_months` nhiều ở vị trí Junior/Middle $\rightarrow$ chỉ trừ rất nhẹ (hoặc cảnh báo `above_max` thay vì phạt nặng).
  3. **Vi phạm điều kiện cứng (`is_strict = true` ở `education` hoặc `requirement_type = "required"` ở `languages` / `certifications.required`):** Trừ điểm rõ ràng nếu không đáp ứng.
  4. **Rủi ro hồ sơ (`red_flags`):**
     * `job_hopping_detected = true` (ví dụ nhiều công việc liên tiếp dưới 6–12 tháng): trừ mức vừa phải (ví dụ `5–10` điểm), kết hợp gắn cờ để HR cân nhắc.
     * `employment_gaps_months` lớn bất thường (ví dụ trống việc dài không giải thích): trừ mức nhẹ đến vừa.
     * `keyword_stuffing_ratio` cao (nhiều kỹ năng khai báo nhưng không có bằng chứng ở kinh nghiệm/dự án): trừ điểm chống nhồi từ khóa (ví dụ `5–15` điểm).
* **Ràng buộc & Phạm vi:**
  * $P_{\text{penalty}} \ge 0$, nên đặt **trần tối đa** (ví dụ $P_{\text{penalty}} \in [0, 40]$ hoặc $[0, 50]$) để điểm phản ánh đúng mức độ lệch chuẩn chứ không bị "nát điểm" đồng loạt.
  * Sau cùng, áp dụng $\text{clamp}(\text{raw\_score} - P_{\text{penalty}}, 0, 100)$ để luôn giữ `FinalScore` trong $[0, 100]$.

---

## 3. Bảng tổng hợp nhanh

| Thành phần | Thang gốc | Cơ chế tính chính | Lưu ý chống lệch điểm |
| :--- | :--- | :--- | :--- |
| $S_{\text{tech}}$ | `0 – 100` | Đối chiếu `canonical` + `proven_skills` + `min_proficiency` (`must_have` vs `nice_to_have`) | Chỉ liệt kê kỹ năng mà không có trong dự án/kinh nghiệm chỉ được điểm thấp |
| $S_{\text{exp\_depth}}$ | `0 – 100` | Rubric LLM (`complexity`, `impact`, `ownership`, `evidence_quote`) + đối chiếu `experience_range` | Ưu tiên bằng chứng có số liệu & quyền làm chủ thật; tách request riêng với bước parse |
| $S_{\text{domain}}$ | `0 – 100` | Khớp `domains` & `technical_focus` + độ tương đồng ngữ nghĩa (`pgvector`/reranker) | Không khớp domain cứng vẫn tính tương đồng ngữ nghĩa để tránh `0` oan |
| $S_{\text{edu}}$ | `0 – 100` | Bậc học vấn vs `required_degree`, `is_tech_major` / `preferred_majors`, GPA chuẩn hóa | Không để bằng cấp/GPA lấn át năng lực làm việc thực tế |
| $S_{\text{lang\_cert}}$ | `0 – 100` | Khớp `languages` (`requirement_type`, `min_level`) + `certifications` & `credibility_tier` | Kiểm tra hiệu lực chứng chỉ; JD không yêu cầu thì cho điểm cơ sở hợp lý |
| $P_{\text{penalty}}$ | `>= 0` (có cap) | Trừ trực tiếp cho thiếu `must_have`, thiếu `min_experience_months`, vi phạm `required`/`is_strict`, `red_flags` | Luôn có trần phạt và kẹp kết quả cuối bằng `clamp(..., 0, 100)` |