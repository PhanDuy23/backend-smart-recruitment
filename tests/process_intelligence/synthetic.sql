-- Isolated integration fixture. Fixed business IDs, no personal data.
CREATE TABLE recruitment_sessions(id uuid PRIMARY KEY, jd_id uuid, created_at timestamptz DEFAULT now(),
 status text DEFAULT 'OPEN', assigned_hr_id uuid, headcount int DEFAULT 1, sla_due_at timestamptz,
 application_deadline timestamptz);
CREATE TABLE cvs(id uuid PRIMARY KEY, recruitment_session_id uuid, interview_schedule text, status text);
CREATE TABLE offers(id uuid PRIMARY KEY, recruitment_session_id uuid, cv_id uuid, created_at timestamptz DEFAULT now(), status text);
CREATE TABLE gmail_cv_imports(id text PRIMARY KEY, imported_at timestamptz, recruitment_session_id uuid, cv_id uuid, routing_reason text);
CREATE TABLE gmail_intake_events(id uuid PRIMARY KEY, created_at timestamptz, session_id uuid, import_id text, action text, actor_id uuid);
CREATE TABLE jd_approval_events(id uuid PRIMARY KEY, created_at timestamptz, jd_id uuid, action text, actor_id uuid);
CREATE TABLE candidate_emails(id uuid PRIMARY KEY, sent_at timestamptz, session_id uuid, cv_id uuid, status text, kind text, import_id text);
INSERT INTO recruitment_sessions(id) VALUES ('00000000-0000-0000-0000-000000000001');
INSERT INTO cvs VALUES ('00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001',NULL,'ACTIVE');
INSERT INTO offers SELECT '00000000-0000-0000-0000-000000000003',recruitment_session_id,id,now(),'OFFER_SENT' FROM cvs;
INSERT INTO gmail_cv_imports SELECT 'fixture-import',now(),recruitment_session_id,id,'EMAIL_ALIAS' FROM cvs;
INSERT INTO gmail_intake_events SELECT gen_random_uuid(),now(),recruitment_session_id,'fixture-import','accept',NULL FROM cvs;
INSERT INTO jd_approval_events VALUES(gen_random_uuid(),now(),gen_random_uuid(),'APPROVED',NULL);
INSERT INTO candidate_emails SELECT gen_random_uuid(),now(),recruitment_session_id,id,'SENT','INTERVIEW' FROM cvs;
