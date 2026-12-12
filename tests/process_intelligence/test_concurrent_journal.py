"""Run the same decision and backfill from independent PostgreSQL transactions."""

import importlib.util
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from tests.process_intelligence.test_foundation import ROOT, URL


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='local PostgreSQL only'
)
def test_concurrent_writers_and_backfill():
    name = 'pi_race_' + uuid4().hex
    admin = create_engine(URL, isolation_level='AUTOCOMMIT')
    engine = create_engine(URL.rsplit('/', 1)[0] + '/' + name)
    with admin.connect() as conn:
        conn.exec_driver_sql('CREATE DATABASE ' + name)
    try:
        spec = importlib.util.spec_from_file_location(
            'revision', ROOT / 'migrations/versions/p01_process_event_foundation.py'
        )
        rev = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rev)
        with engine.begin() as conn:
            conn.exec_driver_sql(Path(__file__).with_name('synthetic.sql').read_text())
            with Operations.context(MigrationContext.configure(conn)):
                rev.upgrade()
        gate = Barrier(4)

        def write(statement: str) -> None:
            with engine.begin() as conn:
                gate.wait(timeout=10)
                conn.exec_driver_sql(statement)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(
                pool.map(
                    write,
                    ["update offers set status='ACCEPTED'"] * 2
                    + [
                        'call pi.backfill()',
                        "update candidate_emails set status='SENT'",
                    ],
                )
            )
        with engine.begin() as conn:
            sql = conn.exec_driver_sql
            assert (
                sql(
                    "select count(*) from pi.event where activity='email.sent'"
                ).scalar()
                == 1
            )
            assert (
                sql(
                    "select count(*) from pi.event where activity='offer.status'"
                ).scalar()
                == 1
            )
            assert (
                sql("select count(*) from pi.event where origin='backfill'").scalar()
                == 5
            )
            assert (
                sql("select count(*) from pi.event where origin='snapshot'").scalar()
                == 1
            )
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.exec_driver_sql('DROP DATABASE ' + name)
        admin.dispose()
