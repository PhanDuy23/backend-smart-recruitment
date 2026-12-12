"""Recruitment event foundation. PostgreSQL only; independent analytics schema."""

# ruff: noqa: INP001, S608 -- Alembic revision; all SQL identifiers are constants here.
from alembic import op

revision = 'p01_process_event_foundation'
down_revision = 'o01_cv_final_score_column'
branch_labels = None
depends_on = None

# A source row with a trustworthy timestamp can be imported repeatedly.
# Each projection returns the same columns, both for backfill and for live writes.
SOURCES = {
    'jd_approval_events': (
        'jd.decision',
        """SELECT id, created_at, jd_id, NULL::uuid, NULL::uuid,
                  jsonb_build_object('action', action), actor_id FROM jd_approval_events""",
    ),
    'gmail_cv_imports': (
        'application.imported',
        """SELECT id, imported_at, NULL::uuid,
                  CASE WHEN routing_reason <> 'MANUAL_ASSIGNMENT' THEN recruitment_session_id END,
                  cv_id, '{}'::jsonb, NULL::uuid FROM gmail_cv_imports""",
    ),
    'gmail_intake_events': (
        'application.intake_action',
        """SELECT e.id, e.created_at, NULL::uuid, e.session_id, i.cv_id,
                  jsonb_build_object('action', e.action), e.actor_id
           FROM gmail_intake_events e JOIN gmail_cv_imports i ON i.id=e.import_id""",
    ),
    'candidate_emails': (
        'email.sent',
        """SELECT m.id, m.sent_at, NULL::uuid, m.session_id, coalesce(m.cv_id, i.cv_id),
                  jsonb_build_object('kind', m.kind), NULL::uuid FROM candidate_emails m
           LEFT JOIN gmail_cv_imports i ON i.id=m.import_id
           WHERE m.status='SENT' AND m.sent_at IS NOT NULL""",
    ),
    'offers': (
        'offer.created',
        """SELECT id, created_at, NULL::uuid, recruitment_session_id, cv_id,
                  '{}'::jsonb, NULL::uuid FROM offers""",
    ),
}

# Only allowlisted operational fields can reach the event journal.
SESSION_FIELDS = (
    'status',
    'assigned_hr_id',
    'headcount',
    'sla_due_at',
    'application_deadline',
)


def session_values(record: str) -> str:
    fields = ', '.join(f"'{field}', {record}.{field}" for field in SESSION_FIELDS)
    return f'jsonb_build_object({fields})'


def install_trigger(table: str, name: str, timing: str, body: str) -> None:
    op.execute(f"""
        CREATE FUNCTION pi.{name}() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $fn$
        BEGIN
            {body}
            RETURN NEW;
        END
        $fn$""")
    op.execute(
        f'CREATE TRIGGER {name} AFTER {timing} ON {table} '
        f'FOR EACH ROW EXECUTE FUNCTION pi.{name}()'
    )
    op.execute(f'REVOKE ALL ON FUNCTION pi.{name}() FROM PUBLIC')


def copy_sql(table: str, activity: str, origin: str, condition: str) -> str:
    return f"""
        INSERT INTO pi.event(activity, source_table, source_id, occurred_at,
                             jd_id, session_id, cv_id, facts, actor_id, origin, dedup_key)
        SELECT '{activity}', '{table}', sid::text, ts, jd, sess, cv, facts, actor,
               '{origin}', '{activity}/' || sid FROM pi.src_{table} {condition}
        ON CONFLICT (dedup_key) DO NOTHING"""


def upgrade() -> None:
    op.execute('CREATE SCHEMA pi')
    op.execute(
        'CREATE TABLE pi.catalog (activity text PRIMARY KEY, case_type text NOT NULL)'
    )
    activities = {
        **{name: 'application' for name, _ in SOURCES.values()},
        'jd.decision': 'jd',
        'session.opened': 'session',
        'session.observed': 'session',
        'session.changed': 'session',
        'offer.status': 'application',
        'interview.schedule_set': 'application',
        'interview.schedule_edited': 'application',
        'interview.schedule_removed': 'application',
        'application.status': 'application',
    }
    for activity, case_type in activities.items():
        op.execute(f"INSERT INTO pi.catalog VALUES ('{activity}', '{case_type}')")
    op.execute("""
        CREATE TABLE pi.event (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            activity text NOT NULL REFERENCES pi.catalog,
            source_table text NOT NULL, source_id text NOT NULL,
            occurred_at timestamptz NOT NULL, recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            jd_id uuid, session_id uuid, cv_id uuid, actor_id uuid,
            facts jsonb NOT NULL DEFAULT '{}',
            origin text NOT NULL CHECK (origin IN ('live','backfill','snapshot')),
            dedup_key text UNIQUE
        )""")
    op.execute(
        'CREATE INDEX pi_event_trace ON pi.event(session_id, cv_id, occurred_at, id)'
    )
    op.execute('CREATE INDEX pi_event_activity ON pi.event(activity, occurred_at)')
    # Install all live writers before seeding. Transactional DDL locks the
    # respective writers through commit. No window between backfill and cutover.
    backfills = []
    for table, (activity, query) in SOURCES.items():
        view = f'pi.src_{table}'
        op.execute(
            f'CREATE VIEW {view} (sid, ts, jd, sess, cv, facts, actor) AS {query}'
        )

        timing = (
            'INSERT OR UPDATE OF status, sent_at'
            if table == 'candidate_emails'
            else 'INSERT'
        )
        install_trigger(
            table,
            f'capture_{table}',
            timing,
            copy_sql(table, activity, 'live', 'WHERE sid=NEW.id') + ';',
        )
        backfills.append(copy_sql(table, activity, 'backfill', ''))

    new, old = session_values('NEW'), session_values('OLD')
    install_trigger(
        'recruitment_sessions',
        'capture_session',
        'INSERT OR UPDATE OF ' + ', '.join(SESSION_FIELDS),
        f"""
        IF TG_OP='INSERT' THEN
            INSERT INTO pi.event(activity,source_table,source_id,occurred_at,jd_id,session_id,facts,origin)
            VALUES (CASE WHEN NEW.status='OPEN' THEN 'session.opened' ELSE 'session.observed' END,TG_TABLE_NAME,NEW.id::text,NEW.created_at,NEW.jd_id,NEW.id,{new},'live');
        ELSIF {new} IS DISTINCT FROM {old} THEN
            INSERT INTO pi.event(activity,source_table,source_id,occurred_at,jd_id,session_id,facts,origin)
            VALUES ('session.changed',TG_TABLE_NAME,NEW.id::text,clock_timestamp(),NEW.jd_id,NEW.id,
                    jsonb_build_object('before',{old},'after',{new}),'live');
        END IF;""",
    )

    install_trigger(
        'offers',
        'capture_offer_status',
        'INSERT OR UPDATE OF status',
        """
        IF TG_OP='INSERT' OR OLD.status IS DISTINCT FROM NEW.status THEN
            INSERT INTO pi.event(activity,source_table,source_id,occurred_at,session_id,cv_id,facts,origin)
            VALUES ('offer.status',TG_TABLE_NAME,NEW.id::text,clock_timestamp(),NEW.recruitment_session_id,
                    NEW.cv_id,jsonb_build_object('before',OLD.status,'after',NEW.status),'live');
        END IF;""",
    )

    install_trigger(
        'cvs',
        'capture_cv_change',
        'INSERT OR UPDATE OF interview_schedule, status',
        """
        IF NEW.interview_schedule IS DISTINCT FROM OLD.interview_schedule THEN
            INSERT INTO pi.event(activity,source_table,source_id,occurred_at,session_id,cv_id,origin)
            VALUES (CASE WHEN NEW.interview_schedule IS NULL THEN 'interview.schedule_removed'
                    WHEN OLD.interview_schedule IS NULL THEN 'interview.schedule_set'
                    ELSE 'interview.schedule_edited' END,TG_TABLE_NAME,NEW.id::text,
                    clock_timestamp(),NEW.recruitment_session_id,NEW.id,'live');
        END IF;
        IF NEW.status IS DISTINCT FROM OLD.status THEN
            INSERT INTO pi.event(activity,source_table,source_id,occurred_at,session_id,cv_id,facts,origin)
            VALUES ('application.status',TG_TABLE_NAME,NEW.id::text,clock_timestamp(),NEW.recruitment_session_id,
                    NEW.id,jsonb_build_object('before',OLD.status,'after',NEW.status),'live');
        END IF;""",
    )
    statements = ';'.join(backfills)
    op.execute(f"""CREATE PROCEDURE pi.backfill() LANGUAGE plpgsql AS $proc$
               BEGIN {statements}; END $proc$""")
    op.execute('REVOKE ALL ON PROCEDURE pi.backfill() FROM PUBLIC')
    op.execute('CALL pi.backfill()')
    op.execute(f"""
        INSERT INTO pi.event(activity,source_table,source_id,occurred_at,jd_id,session_id,facts,origin)
        SELECT 'session.observed','recruitment_sessions',s.id::text,clock_timestamp(),s.jd_id,s.id,
               {session_values('s')},'snapshot' FROM recruitment_sessions s""")
    op.execute("""
        CREATE VIEW pi.session_history AS SELECT session_id, occurred_at AS valid_from,
            lead(occurred_at) OVER (PARTITION BY session_id ORDER BY occurred_at,id) AS valid_to,
            coalesce(facts->'after', facts) AS state, origin, id
        FROM pi.event WHERE activity IN ('session.opened','session.changed','session.observed')""")
    op.execute("""
        CREATE VIEW pi.application_trace AS SELECT e.* FROM pi.event e
        JOIN pi.catalog c USING(activity) WHERE c.case_type='application'
        AND session_id IS NOT NULL AND cv_id IS NOT NULL""")
    op.execute("""
        CREATE VIEW pi.accepted_hires AS SELECT session_id, cv_id, min(occurred_at) AS accepted_at
        FROM pi.application_trace WHERE activity='offer.status' AND facts->>'after'='ACCEPTED'
        GROUP BY session_id,cv_id""")

    op.execute("""
        CREATE VIEW pi.data_quality AS
        SELECT e.id AS event_id, e.activity,
            CASE WHEN e.session_id IS NULL THEN 'session_unknown'
                 WHEN e.cv_id IS NULL THEN 'cv_unknown'
                 WHEN c.id IS NULL THEN 'cv_no_longer_present'
                 WHEN c.recruitment_session_id IS DISTINCT FROM e.session_id
                      THEN 'session_differs_from_current_cv'
            END AS issue
        FROM pi.event e JOIN pi.catalog k USING(activity)
        LEFT JOIN cvs c ON c.id=e.cv_id WHERE k.case_type='application'
        AND (e.session_id IS NULL OR c.id IS NULL
             OR c.recruitment_session_id IS DISTINCT FROM e.session_id)""")


def downgrade() -> None:
    for table, name in [
        *((table, f'capture_{table}') for table in SOURCES),
        ('recruitment_sessions', 'capture_session'),
        ('offers', 'capture_offer_status'),
        ('cvs', 'capture_cv_change'),
    ]:
        op.execute(f'DROP TRIGGER {name} ON {table}')
        op.execute(f'DROP FUNCTION pi.{name}()')
    op.execute('DROP PROCEDURE pi.backfill()')
    for view in [
        'data_quality',
        'accepted_hires',
        'application_trace',
        'session_history',
        *(f'src_{t}' for t in SOURCES),
    ]:
        op.execute(f'DROP VIEW pi.{view}')
    op.execute('DROP TABLE pi.event')
    op.execute('DROP TABLE pi.catalog')
    op.execute('DROP SCHEMA pi')
