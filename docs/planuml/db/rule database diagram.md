# Rule Database Diagram (ERD — PlantUML)

Áp dụng khi vẽ sơ đồ cơ sở dữ liệu thể hiện cấu trúc bảng, cột, khóa và quan hệ thực tế trong DB.

---

## 1. Ký hiệu & cú pháp

- Dùng keyword `entity` (không dùng `class`) để khai báo bảng.
- Tên bảng dùng **snake_case** khớp với tên bảng thực trong DB (ví dụ: `cvs`, `job_descriptions`).
- Mỗi cột ghi theo định dạng: `[modifier] tên_cột : KIỂU_DB [ràng_buộc]`
  - `*` = NOT NULL
  - `+` = nullable
  - Ràng buộc đặt trong `<<...>>`: `<<PK>>`, `<<FK>>`, `<<UQ>>`, `<<PK,FK>>`
- Dùng `--` để phân tách nhóm cột PK với phần còn lại bên trong entity.
- Quan hệ dùng ký hiệu ERD crow's foot của PlantUML:
  - `||--||` : một — một
  - `||--o{` : một — nhiều (bên nhiều nullable)
  - `||--|{` : một — nhiều (bên nhiều NOT NULL)
  - `}o--o{` : nhiều — nhiều
- Nhãn quan hệ ghi tên cột FK, đặt trong `" "`, tiếng Việt có dấu hoặc tên kỹ thuật ngắn.

---

## 2. Nội dung hiển thị

- Hiển thị **tất cả cột nghiệp vụ quan trọng**; có thể lược bỏ `created_at`, `updated_at` nếu diagram quá dày — nhưng phải nhất quán trong toàn file.
- Ghi rõ **kiểu DB thực**: `UUID`, `VARCHAR(n)`, `TEXT`, `INTEGER`, `NUMERIC(p,s)`, `BOOLEAN`, `DATE`, `TIMESTAMP WITH TIME ZONE`, `JSONB`, `VECTOR(n)`.
- Hiển thị **unique constraint quan trọng** bằng `<<UQ>>` trên cột hoặc ghi chú `note`.
- Không liệt kê index kỹ thuật thuần túy (index phục vụ performance, không ảnh hưởng nghiệp vụ).
- Với cột JSONB có cấu trúc nghiệp vụ rõ ràng (ví dụ `proven_skills`, `red_flags`), thêm `note` mô tả schema bên trong.

---

## 3. Tổ chức & layout

- Nhóm bảng theo **package** domain giống entity diagram: `Người dùng`, `Mô tả Công Việc`, `Hồ Sơ CV`, `Tích hợp Gmail`, `AI Embedding`.
- Tên package dùng **tiếng Việt có dấu**.
- Áp dụng `skinparam linetype ortho`, `skinparam nodesep`, `skinparam ranksep` để tránh chồng dây.
- Dùng `together {}` để nhóm bảng liên quan vào cùng rank khi cần.
- Dùng `-[hidden]->` để căn vị trí tương đối giữa các bảng/nhóm.
- Tắt `skinparam shadowing false`, bật `skinparam DefaultFontName Arial`, `skinparam ArrowFontSize 11`.

---

## 4. Chất lượng & độ chính xác

- Tên bảng, tên cột, kiểu dữ liệu phải **đọc từ ORM models thực tế**, không được đoán.
- FK phải khớp đúng bảng đích (`ForeignKey('ten_bang.id')`).
- Với cột JSONB phức tạp (`proven_skills`, `must_have_skills`...) — đọc domain entity hoặc docs để ghi đúng, không tự gán `JSONB` chung chung nếu có thể mô tả cụ thể hơn.
- Không bịa thêm bảng hoặc cột ngoài schema thực.
- Mỗi diagram xuất thành file `.puml` riêng biệt, không nhúng vào `.md`.

---

## 5. Phân chia file nếu schema lớn

Nếu tổng số bảng > 12, tách thành nhiều file theo domain:

| File | Nội dung |
|---|---|
| `database-core.puml` | users, job_descriptions, recruitment_sessions, jd_approval_events |
| `database-cv.puml` | candidates, cvs, cv_files, work_experiences, educations, projects, certificates, skills, cv_skills, languages, cv_languages, cv_levels |
| `database-operations.puml` | offers, user_availability_schedules, user_availability_slots, notifications |
| `database-gmail.puml` | gmail_connections, gmail_sync_states, gmail_cv_imports, gmail_intake_events, candidate_emails, oauth_states |
| `database-ai.puml` | cv_embeddings, jd_embeddings |
