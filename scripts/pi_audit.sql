WITH hires AS (
 SELECT recruitment_session_id, count(DISTINCT cv_id) AS n
 FROM offers WHERE status='ACCEPTED' GROUP BY recruitment_session_id
)
SELECT current_timestamp AS measured_at,
 (SELECT count(*) FROM recruitment_sessions) sessions,
 (SELECT count(*) FROM cvs) cv_unique_including_deleted,
 (SELECT count(*) FROM cvs WHERE deleted_at IS NULL) cv_live,
 (SELECT count(*) FROM gmail_cv_imports) imports,
 (SELECT count(DISTINCT cv_id) FROM gmail_cv_imports) imported_cv,
 (SELECT count(imported_at) FROM gmail_cv_imports) import_timestamp,
 (SELECT count(*) FROM gmail_cv_imports WHERE screening_result <> 'PENDING') screening_decided,
 (SELECT count(screened_at) FROM gmail_cv_imports WHERE screening_result <> 'PENDING') screening_timestamp,
 (SELECT count(*) FROM gmail_cv_imports WHERE intake_status='ACCEPTED') intake_accepted,
 (SELECT count(*) FROM gmail_intake_events) intake_events,
 (SELECT count(*) FROM jd_approval_events) jd_events,
 (SELECT count(*) FROM candidate_emails WHERE status='SENT') sent,
 (SELECT count(sent_at) FROM candidate_emails WHERE status='SENT') sent_timestamp,
 (SELECT count(*) FROM offers) offers_total,
 (SELECT count(*) FROM offers WHERE status='ACCEPTED') accepted_offers,
 (SELECT count(*) FROM cvs WHERE upper(status::text)='HIRED' AND deleted_at IS NULL) hired_live,
 (SELECT count(*) FROM recruitment_sessions s JOIN hires h ON h.recruitment_session_id=s.id WHERE h.n >= s.headcount) target_met_today,
 (SELECT count(sla_due_at) FROM recruitment_sessions) sessions_with_sla,
 (SELECT count(application_deadline) FROM recruitment_sessions) sessions_with_intake_deadline;
