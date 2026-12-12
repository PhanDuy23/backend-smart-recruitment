"""Opt-in PostgreSQL integration tests. Never use application settings or the ATS DB."""

import importlib.util
import os
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

ROOT = Path(__file__).resolve().parents[2]
URL = 'postgresql+psycopg2://pi_test@127.0.0.1:55439/pi_synthetic'
pytestmark = pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1',
    reason='requires isolated local PostgreSQL fixture',
)


@pytest.fixture
def db():
    engine = create_engine(URL)
    path = ROOT / 'migrations/versions/p01_process_event_foundation.py'
    spec = importlib.util.spec_from_file_location('pi_revision', path)
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            conn.exec_driver_sql(Path(__file__).with_name('synthetic.sql').read_text())
            with Operations.context(MigrationContext.configure(conn)):
                revision.upgrade()
                yield conn.exec_driver_sql, revision
        finally:
            tx.rollback()
    engine.dispose()


def test_backfill_and_downgrade(db):
    sql, revision = db
    sql('call pi.backfill()')
    assert sql("select count(*) from pi.event where origin='backfill'").scalar() == 5
    assert sql('select count(*) from pi.accepted_hires').scalar() == 0
    assert sql("select state->>'headcount' from pi.session_history").scalar() == '1'
    revision.downgrade()
    assert sql("select to_regnamespace('pi')").scalar() is None
    assert sql('select count(*) from offers').scalar() == 1
    revision.upgrade()
    assert sql('select count(*) from pi.event').scalar() == 6


def test_retry_and_multiple_transitions(db):
    sql, _ = db
    sql("update candidate_emails set status='SENT'")
    sql("update offers set status='ACCEPTED'")
    sql("update offers set status='ACCEPTED'")
    sql("update cvs set interview_schedule='private contact detail'")
    sql(
        "update cvs set interview_schedule='other private detail', status='INTERVIEW_PASSED'"
    )
    sql('update cvs set interview_schedule=NULL')
    assert (
        sql("select count(*) from pi.event where activity='email.sent'").scalar() == 1
    )
    assert (
        sql("select count(*) from pi.event where activity='offer.status'").scalar() == 1
    )
    assert sql('select count(*) from pi.accepted_hires').scalar() == 1
    assert (
        sql("select count(*) from pi.event where activity like 'interview.%%'").scalar()
        == 3
    )
    assert (
        sql(
            "select count(*) from pi.event where facts::text like '%%private%%'"
        ).scalar()
        == 0
    )


def test_transaction_and_writer_failure(db):
    sql, _ = db
    sql('savepoint before_change')
    sql('update recruitment_sessions set headcount=2')
    assert sql('select count(*) from pi.session_history').scalar() == 2
    sql('rollback to savepoint before_change')
    assert sql('select count(*) from pi.session_history').scalar() == 1
    sql("delete from pi.catalog where activity='session.changed'")
    sql('savepoint missing_catalog')
    with pytest.raises(IntegrityError):
        sql('update recruitment_sessions set headcount=3')
    sql('rollback to savepoint missing_catalog')
    assert sql('select headcount from recruitment_sessions').scalar() == 1


def test_repeated_session_changes_and_orphan_lineage(db):
    sql, _ = db
    for target in (2, 2, 1, 2):
        sql('update recruitment_sessions set headcount=%s', (target,))
    assert sql("""
        select array_agg((facts->'after'->>'headcount')::int order by id)
        from pi.event where activity='session.changed'
    """).scalar() == [2, 1, 2]
    sql("""
        insert into gmail_cv_imports
        select 'unlinked-' || i, now(), s.id, gen_random_uuid(), 'EMAIL_ALIAS'
        from recruitment_sessions s cross join generate_series(1,3) i
    """)
    sql('call pi.backfill()')
    assert (
        sql(
            "select count(*) from pi.data_quality where issue='cv_no_longer_present'"
        ).scalar()
        == 3
    )
    assert (
        sql("select count(*) from pi.event where source_id like 'unlinked-%%'").scalar()
        == 3
    )


def test_missing_session_and_repeated_decisions(db):
    sql, _ = db
    sql(
        "insert into gmail_cv_imports select 'unrouted',now(),NULL,id,'NOT_ROUTED' from cvs"
    )
    assert (
        sql(
            "select count(*) from pi.application_trace where source_id='unrouted'"
        ).scalar()
        == 0
    )
    for action in ('screening_passed', 'screening_rejected', 'screening_passed'):
        sql(
            'insert into gmail_intake_events select gen_random_uuid(),now(),recruitment_session_id,'
            "'fixture-import',%s,NULL from cvs",
            (action,),
        )
    assert (
        sql(
            "select count(*) from pi.application_trace where activity='application.intake_action'"
        ).scalar()
        == 4
    )


def test_live_insert_lifecycle_and_quality(db):
    sql, _ = db
    sql('insert into recruitment_sessions(id) values(gen_random_uuid())')
    sql(
        "insert into offers select gen_random_uuid(),recruitment_session_id,id,now(),'PENDING_OFFER' from cvs"
    )
    sql("update offers set status='CANCELLED' where status='PENDING_OFFER'")
    assert (
        sql("select count(*) from pi.event where activity='session.opened'").scalar()
        == 1
    )
    assert (
        sql("select count(*) from pi.event where activity='offer.status'").scalar() == 2
    )
    assert sql('select count(*) from pi.accepted_hires').scalar() == 0
    sql(
        "insert into gmail_cv_imports select 'orphan',now(),id,gen_random_uuid(),'EMAIL_ALIAS' from recruitment_sessions limit 1"
    )
    assert (
        sql(
            "select count(*) from pi.data_quality where issue='cv_no_longer_present'"
        ).scalar()
        == 1
    )
    sql(
        'insert into candidate_emails select gen_random_uuid(),now(),recruitment_session_id,NULL,'
        "'SENT','INTERVIEW','fixture-import' from cvs"
    )
    assert (
        sql(
            "select count(*) from pi.application_trace where activity='email.sent'"
        ).scalar()
        == 2
    )
