# Biểu đồ Lớp Thực Thể — Hệ Thống Tuyển Dụng Thông Minh

> Nguồn: sinh tự động từ ORM models của project `backend-smart-recruitment`.  
> Chuẩn: PlantUML Class Diagram — phục vụ luận văn tốt nghiệp PTIT.  
> Chia thành **4 sub-diagram** theo nhóm chức năng.

---

## Diagram 1 — Quản lý Tuyển Dụng

> Phạm vi: Người dùng hệ thống, thông tin công ty, mô tả công việc, phiên tuyển dụng và luồng duyệt JD.

```plantuml
@startuml Diagram1_Recruitment_Management
skinparam classAttributeIconSize 0
skinparam classFontSize 12
skinparam packageFontSize 13
skinparam linetype ortho
skinparam nodesep 60
skinparam ranksep 80
hide empty methods

package "Nguoi dung & Cong ty" #DDEEFF {

    class User {
        + id : UUID <<PK>>
        --
        + username : String(15)
        + fullname : String(50)
        + email : String(255)
        + password : String(255)
        + gender : Gender
        + role : Role
        + is_active : Boolean
        + is_verified : Boolean
        + avatar_url : String(512)
        + phone_number : String(15)
        + deleted_at : DateTime
        + created_at : DateTime
        + updated_at : DateTime
    }

    class CompanyProfile {
        + id : UUID <<PK>>
        --
        + name : String(255)
        + website : String(500)
        + address : Text
        + phone : String(30)
        + email : String(255)
        + established_date : Date
        + description : Text
        + logo_url : Text
        + email_signature : Text
    }
}

package "Mo ta Cong Viec & Phien Tuyen Dung" #FFEEDD {

    class JobDescription {
        + id : UUID <<PK>>
        --
        + role : String(255)
        + level : String(50)
        + skills : JSONB
        + description : Text
        + required_experience : Text
        + employment_type : String(30)
        + work_location : Text
        + work_mode : String(20)
        + min_experience_months : Integer
        + max_experience_months : Integer
        + must_have_skills : JSONB
        + nice_to_have_skills : JSONB
        + domains : JSONB
        + technical_focus : JSONB
        + education : JSONB
        + languages : JSONB
        + certifications : JSONB
        + scoring_weights : JSONB
        + parse_status : String(30)
        + status : String(30)
        + reason : Text
        + contact_email : String(255)
        + contact_phone : String(30)
        + created_by : UUID <<FK>>
        + created_at : DateTime
        + updated_at : DateTime
    }

    class RecruitmentSession {
        + id : UUID <<PK>>
        --
        + intake_code : String(40)
        + application_email : String(255)
        + jd_id : UUID <<FK>>
        + hiring_manager_id : UUID <<FK>>
        + headcount : Integer
        + hired_count : Integer
        + salary_min : Numeric
        + salary_max : Numeric
        + currency : String(3)
        + department_id : UUID
        + assigned_hr_id : UUID <<FK>>
        + sla_due_at : DateTime
        + application_deadline : DateTime
        + status : String(10)
        + created_at : DateTime
        + updated_at : DateTime
    }

    class JdApprovalEvent {
        + id : UUID <<PK>>
        --
        + jd_id : UUID <<FK>>
        + actor_id : UUID <<FK>>
        + action : String(30)
        + reason : Text
        + created_at : DateTime
    }
}

' Layout hints
User -[hidden]right-> CompanyProfile
JobDescription -[hidden]right-> RecruitmentSession

' Relationships
User "1" --> "0..*" JobDescription : created_by
User "1" --> "0..*" JdApprovalEvent : actor_id
User "1" --> "0..*" RecruitmentSession : hiring_manager_id
User "1" --> "0..*" RecruitmentSession : assigned_hr_id
JobDescription "1" --> "0..*" RecruitmentSession : jd_id
JobDescription "1" --> "0..*" JdApprovalEvent : jd_id

@enduml
```

---

## Diagram 2 — Quản lý Hồ Sơ Ứng Viên

> Phạm vi: Ứng viên, CV và toàn bộ thành phần chi tiết của CV (kinh nghiệm, học vấn, dự án, kỹ năng, ngôn ngữ, chứng chỉ, file đính kèm).

```plantuml
@startuml Diagram2_Candidate_CV
skinparam classAttributeIconSize 0
skinparam classFontSize 12
skinparam packageFontSize 13
skinparam linetype ortho
skinparam nodesep 50
skinparam ranksep 70
hide empty methods

package "Ung Vien" #EEFFDD {

    class Candidate {
        + id : UUID <<PK>>
        --
        + full_name : String(255)
        + email : String(255)
        + phone_number : String(50)
        + address : Text
        + date_of_birth : DateTime
        + gender : Gender
        + linked_in_url : String(500)
        + github_url : String(500)
        + portfolio_url : String(500)
        + deleted_at : DateTime
        + created_at : DateTime
        + updated_at : DateTime
    }

    class CvLevel {
        + id : UUID <<PK>>
        --
        + name : String(50)
        + description : Text
        + order : Integer
        + created_at : DateTime
        + updated_at : DateTime
    }
}

package "CV" #D5F5E3 {

    class Cv {
        + id : UUID <<PK>>
        --
        + candidate_id : UUID <<FK>>
        + recruitment_session_id : UUID <<FK>>
        + cv_level_id : UUID <<FK>>
        + title : String(255)
        + summary : Text
        + note : Text
        + interview_schedule : String(2000)
        + total_months_of_experience : Integer
        + processing_status : CvProcessingStatus
        + status : CvStatus
        + cv_structured_json : JSONB
        + experience_stats : JSONB
        + proven_skills : JSONB
        + red_flags : JSONB
        + deleted_at : DateTime
        + created_at : DateTime
        + updated_at : DateTime
    }

    class CvFile {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + file_name : String(500)
        + file_path : String(1000)
        + file_type : CvFileType
        + file_size : Integer
        + extracted_text : Text
        + extraction_report : JSONB
        + processing_status : CvProcessingStatus
        + is_primary : Boolean
        + created_at : DateTime
        + updated_at : DateTime
    }

    class WorkExperience {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + company_name : String(255)
        + position : String(255)
        + employment_type : EmploymentType
        + location : String(255)
        + start_date : DateTime
        + end_date : DateTime
        + is_current : Boolean
        + description : Text
        + responsibilities : Text
        + achievements : Text
        + duration_months : Integer
        + skills_canonical : JSONB
        + domains : JSONB
        + technical_focus : JSONB
        + depth_evaluation : JSONB
        + created_at : DateTime
        + updated_at : DateTime
    }

    class Education {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + institution : String(255)
        + degree : String(255)
        + field_of_study : String(255)
        + start_date : DateTime
        + end_date : DateTime
        + gpa : Numeric
        + gpa_scale : Numeric
        + is_tech_major : Boolean
        + description : Text
        + created_at : DateTime
        + updated_at : DateTime
    }

    class Project {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + name : String(255)
        + description : Text
        + role : String(255)
        + start_date : DateTime
        + end_date : DateTime
        + team_size : Integer
        + responsibilities : Text
        + achievements : Text
        + project_url : String(500)
        + github_url : String(500)
        + duration_months : Integer
        + has_public_repo : Boolean
        + skills_canonical : JSONB
        + domains : JSONB
        + technical_focus : JSONB
        + depth_evaluation : JSONB
        + created_at : DateTime
        + updated_at : DateTime
    }

    class Certificate {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + name : String(255)
        + issuing_organization : String(255)
        + issue_date : DateTime
        + expiration_date : DateTime
        + credential_id : String(255)
        + credential_url : String(500)
        + description : Text
        + credibility_tier : String(30)
        + created_at : DateTime
        + updated_at : DateTime
    }
}

package "Ky nang & Ngon ngu" #FEF9E7 {

    class Skill {
        + id : UUID <<PK>>
        --
        + skill_type : SkillType
        + name : String(100)
        + description : Text
        + canonical : String(100)
        + created_at : DateTime
        + updated_at : DateTime
    }

    class CvSkill {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + skill_id : UUID <<FK>>
        + months_of_experience : Integer
        + created_at : DateTime
        + updated_at : DateTime
    }

    class Language {
        + id : UUID <<PK>>
        --
        + name : String(100)
        + code : String(20)
        + created_at : DateTime
        + updated_at : DateTime
    }

    class CvLanguage {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + language_id : UUID <<FK>>
        + proficiency : Proficiency
        + certificate : String(255)
        + created_at : DateTime
        + updated_at : DateTime
    }
}

' Layout hints
Candidate -[hidden]right-> CvLevel
WorkExperience -[hidden]right-> Education
Project -[hidden]right-> Certificate
Skill -[hidden]right-> Language

' Relationships
Candidate "1" --> "1..*" Cv : candidate_id
CvLevel "1" --> "0..*" Cv : cv_level_id
Cv "1" --> "1..*" CvFile : cv_id
Cv "1" --> "0..*" WorkExperience : cv_id
Cv "1" --> "0..*" Education : cv_id
Cv "1" --> "0..*" Project : cv_id
Cv "1" --> "0..*" Certificate : cv_id
Cv "1" --> "0..*" CvSkill : cv_id
Cv "1" --> "0..*" CvLanguage : cv_id
Skill "1" --> "0..*" CvSkill : skill_id
Language "1" --> "0..*" CvLanguage : language_id

@enduml
```

---

## Diagram 3 — Xử lý Kết Quả & Vận hành

> Phạm vi: Đề xuất tuyển dụng (Offer), lịch khả dụng phỏng vấn, thông báo hệ thống.

```plantuml
@startuml Diagram3_Operations
skinparam classAttributeIconSize 0
skinparam classFontSize 12
skinparam packageFontSize 13
skinparam linetype ortho
skinparam nodesep 60
skinparam ranksep 80
hide empty methods

' Stub - dinh nghia day du o Diagram 1 & 2
class User <<ref>> {
    + id : UUID <<PK>>
}
class Cv <<ref>> {
    + id : UUID <<PK>>
}
class Candidate <<ref>> {
    + id : UUID <<PK>>
}
class RecruitmentSession <<ref>> {
    + id : UUID <<PK>>
}

package "De Xuat Tuyen Dung" #FFEEEE {

    class Offer {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + candidate_id : UUID <<FK>>
        + recruitment_session_id : UUID <<FK>>
        + status : String(30)
        + salary_amount : String(100)
        + salary_numeric : Numeric
        + salary_currency : String(10)
        + start_date : Date
        + deadline : Date
        + work_location : String(255)
        + contract_type : String(50)
        + probation_period : String(50)
        + note : Text
        + rejection_reason : Text
        + created_at : DateTime
        + updated_at : DateTime
    }

    note right of Offer
        status values:
        PENDING_OFFER, OFFER_SET,
        OFFER_SENT, ACCEPTED,
        REJECTED, CANCELLED
        --
        Rang buoc: 1 CV -> 1 Offer
    end note
}

package "Lich Kha Dung" #EEEEFF {

    class UserAvailabilitySchedule {
        + id : UUID <<PK>>
        --
        + user_id : UUID <<FK>>
        + recruitment_session_id : UUID <<FK>>
        + name : String(255)
        + description : Text
        + timezone : String(64)
        + status : String(20)
        + created_at : DateTime
        + updated_at : DateTime
    }

    class UserAvailabilitySlot {
        + id : UUID <<PK>>
        --
        + schedule_id : UUID <<FK>>
        + slot_date : Date
        + start_time : Time
        + end_time : Time
        + created_at : DateTime
        + updated_at : DateTime
    }
}

package "Thong Bao" #FFFFDD {

    class Notification {
        + id : UUID <<PK>>
        --
        + recipient_id : UUID <<FK>>
        + actor_id : UUID <<FK>>
        + event_id : UUID
        + event_type : String(80)
        + title : String(255)
        + message : Text
        + resource_type : String(40)
        + resource_id : UUID
        + context : JSONB
        + created_at : DateTime
        + read_at : DateTime
    }
}

' Layout hints
Offer -[hidden]right-> UserAvailabilitySchedule
Notification -[hidden]left-> UserAvailabilitySchedule
User -[hidden]right-> Cv
Cv -[hidden]right-> Candidate

' Relationships
Cv "1" --> "0..1" Offer : cv_id
Candidate "1" --> "0..*" Offer : candidate_id
RecruitmentSession "1" --> "0..*" Offer : recruitment_session_id
User "1" --> "0..*" UserAvailabilitySchedule : user_id
RecruitmentSession "1" --> "0..*" UserAvailabilitySchedule : recruitment_session_id
UserAvailabilitySchedule "1" --> "1..*" UserAvailabilitySlot : schedule_id
User "1" --> "0..*" Notification : recipient_id
User "0..1" --> "0..*" Notification : actor_id

@enduml
```

---

## Diagram 4 — Tích hợp Gmail & AI Embedding

> Phạm vi: Luồng nhập CV qua email Gmail, gửi email ứng viên, và lưu trữ vector embedding phục vụ semantic search.

```plantuml
@startuml Diagram4_Gmail_AI
skinparam classAttributeIconSize 0
skinparam classFontSize 12
skinparam packageFontSize 13
skinparam linetype ortho
skinparam nodesep 55
skinparam ranksep 75
hide empty methods

' Stub - dinh nghia day du o Diagram 1 & 2
class User <<ref>> {
    + id : UUID <<PK>>
}
class Cv <<ref>> {
    + id : UUID <<PK>>
}
class RecruitmentSession <<ref>> {
    + id : UUID <<PK>>
}
class JobDescription <<ref>> {
    + id : UUID <<PK>>
}

package "Gmail - Ket noi & Dong bo" #FDEBD0 {

    class OAuthState {
        + state_hash : String(64) <<PK>>
        --
        + browser_hash : String(64)
        + admin_id : UUID
        + verifier_encrypted : Text
        + expires_at : DateTime
    }

    class GmailConnection {
        + id : String(20) <<PK>>
        --
        + mailbox : String(255)
        + client_id : String(255)
        + access_encrypted : Text
        + refresh_encrypted : Text
        + expires_at : DateTime
        + connected_at : DateTime
        + connected_by : UUID
        + requires_reconnect : Boolean
    }

    class GmailSyncState {
        + id : String(20) <<PK>>
        --
        + mailbox : String(255)
        + history_id : String(255)
        + bootstrap_history_id : String(255)
        + bootstrap_page_token : Text
        + history_page_token : Text
        + pending_batch : Text
        + last_checked_at : DateTime
        + last_success_at : DateTime
        + next_poll_at : DateTime
        + last_error : Text
        + consecutive_failures : Integer
    }
}

package "Gmail - Xu ly CV & Email" #FAD7A0 {

    class GmailCvImport {
        + id : String(64) <<PK>>
        --
        + mailbox : String(255)
        + message_id : String(255)
        + part_id : String(255)
        + sender : String(500)
        + subject : Text
        + filename : String(500)
        + s3_key : String(1000)
        + cv_id : UUID
        + cv_file_id : UUID
        + recruitment_session_id : UUID <<FK>>
        + recipient_addresses : Text
        + intake_status : String(30)
        + routing_reason : String(60)
        + imported_at : DateTime
        + screening_result : String(20)
        + screening_note : Text
        + screened_by : UUID <<FK>>
        + screened_at : DateTime
    }

    class GmailIntakeEvent {
        + id : UUID <<PK>>
        --
        + import_id : String(64) <<FK>>
        + actor_id : UUID <<FK>>
        + action : String(30)
        + reason : Text
        + session_id : UUID <<FK>>
        + created_at : DateTime
    }

    class CandidateEmail {
        + id : UUID <<PK>>
        --
        + import_id : String(64) <<FK>>
        + cv_id : UUID <<FK>>
        + session_id : UUID <<FK>>
        + kind : String(40)
        + idempotency_key : UUID
        + mailbox : String(255)
        + recipient : String(255)
        + subject : String(200)
        + body : Text
        + requested_by : UUID <<FK>>
        + status : String(20)
        + attempts : Integer
        + revision : Integer
        + rfc_message_id : String(255)
        + gmail_message_id : String(255)
        + gmail_thread_id : String(255)
        + last_error : Text
        + started_at : DateTime
        + sent_at : DateTime
        + created_at : DateTime
        + updated_at : DateTime
    }
}

package "AI - Vector Embedding" #EDE7F6 {

    class CvEmbedding {
        + id : UUID <<PK>>
        --
        + cv_id : UUID <<FK>>
        + embedding_type : EmbeddingType
        + chunk_index : Integer
        + chunk_count : Integer
        + content : Text
        + content_hash : String(64)
        + embedding : Vector(1024)
        + embedding_model : String(100)
        + embedding_dim : Integer
        + metadata : JSONB
        + created_at : DateTime
        + updated_at : DateTime
    }

    class JdEmbedding {
        + id : UUID <<PK>>
        --
        + jd_id : UUID <<FK>>
        + embedding_type : JdEmbeddingType
        + chunk_index : Integer
        + chunk_count : Integer
        + content : Text
        + content_hash : String(64)
        + embedding : Vector(1024)
        + embedding_model : String(100)
        + embedding_dim : Integer
        + metadata : JSONB
        + created_at : DateTime
        + updated_at : DateTime
    }

    note bottom of CvEmbedding
        Model: BAAI/bge-m3, Dims: 1024
        EmbeddingType: SUMMARY, SKILL,
        WORK_EXPERIENCE, PROJECT,
        EDUCATION, CERTIFICATE
    end note

    note bottom of JdEmbedding
        JdEmbeddingType:
        DESCRIPTION, SKILLS, REQUIREMENTS
    end note
}

' Layout hints
OAuthState -[hidden]right-> GmailConnection
GmailConnection -[hidden]right-> GmailSyncState
GmailCvImport -[hidden]right-> CandidateEmail
CvEmbedding -[hidden]right-> JdEmbedding
User -[hidden]right-> Cv
Cv -[hidden]right-> RecruitmentSession

' Relationships
RecruitmentSession "1" --> "0..*" GmailCvImport : recruitment_session_id
User "1" --> "0..*" GmailCvImport : screened_by
GmailCvImport "1" --> "0..*" GmailIntakeEvent : import_id
GmailCvImport "1" --> "0..*" CandidateEmail : import_id
User "1" --> "0..*" GmailIntakeEvent : actor_id
RecruitmentSession "1" --> "0..*" GmailIntakeEvent : session_id
Cv "1" --> "0..*" CandidateEmail : cv_id
RecruitmentSession "1" --> "0..*" CandidateEmail : session_id
User "1" --> "0..*" CandidateEmail : requested_by
Cv "1" --> "0..*" CvEmbedding : cv_id
JobDescription "1" --> "0..*" JdEmbedding : jd_id

@enduml
```

---

## Tổng quan quan hệ liên diagram

```plantuml
@startuml Overview
skinparam rectangleFontSize 13
skinparam linetype ortho
skinparam nodesep 80
skinparam ranksep 60

rectangle "Diagram 1\nQuan ly Tuyen Dung" as D1 #FFEEDD
rectangle "Diagram 2\nHo So Ung Vien" as D2 #EEFFDD
rectangle "Diagram 3\nXu ly Ket Qua" as D3 #FFEEEE
rectangle "Diagram 4\nGmail & AI" as D4 #EDE7F6

D1 -down-> D2 : RecruitmentSession -> Cv
D1 -right-> D3 : RecruitmentSession -> Offer/Schedule
D2 -right-> D3 : Cv -> Offer
D1 -down-> D4 : JobDescription -> JdEmbedding
D2 -down-> D4 : Cv -> CvEmbedding
D1 -down-> D4 : RecruitmentSession -> GmailCvImport

@enduml
```

---

## Ghi chú Enum chính

| Enum | Giá trị |
|---|---|
| `Role` | ADMIN, HR, HIRING_MANAGER |
| `Gender` | MALE, FEMALE, OTHER |
| `CvStatus` | DRAFT, SCREENING, INTERVIEW, OFFER, HIRED, REJECTED |
| `CvProcessingStatus` | PENDING, PROCESSING, DONE, FAILED |
| `SkillType` | TECHNICAL, SOFT |
| `Proficiency` | BEGINNER, ELEMENTARY, INTERMEDIATE, UPPER_INTERMEDIATE, ADVANCED, PROFICIENT |
| `EmploymentType` | FULL_TIME, PART_TIME, INTERNSHIP, CONTRACT, FREELANCE |
| `EmbeddingType` | SUMMARY, SKILL, WORK_EXPERIENCE, PROJECT, EDUCATION, CERTIFICATE |
| `JdEmbeddingType` | DESCRIPTION, SKILLS, REQUIREMENTS |

## Ký hiệu trong diagram

| Ký hiệu | Nghĩa |
|---|---|
| `<<PK>>` | Primary Key |
| `<<FK>>` | Foreign Key |
| `<<ref>>` | Entity stub — định nghĩa đầy đủ ở diagram khác |
| `"1" --> "0..*"` | Quan hệ một-nhiều |
| `"1" --> "0..1"` | Quan hệ một-một (optional) |
