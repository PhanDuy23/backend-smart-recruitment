"""Verify old decimal years convert to months without losing NULLs."""

import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_years_to_months_migration_round_trip():
    path = Path(__file__).parents[2] / 'migrations/versions/c42e9b17a803_experience_in_months.py'
    spec = importlib.util.spec_from_file_location('experience_months_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine('sqlite://')
    try:
        with engine.begin() as conn:
            for table, column in (
                ('cvs', 'total_years_of_experience'),
                ('cv_skills', 'years_of_experience'),
            ):
                conn.execute(sa.text(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY, {column} NUMERIC(5, 2))'))
                conn.execute(sa.text(f'INSERT INTO {table} VALUES (1, 1.50), (2, 0.83), (3, NULL)'))
            with Operations.context(MigrationContext.configure(conn)):
                migration.upgrade()
                for table, column in (
                    ('cvs', 'total_months_of_experience'),
                    ('cv_skills', 'months_of_experience'),
                ):
                    assert conn.execute(sa.text(f'SELECT {column} FROM {table} ORDER BY id')).scalars().all() == [18, 10, None]
                migration.downgrade()
                assert conn.execute(sa.text('SELECT years_of_experience FROM cv_skills ORDER BY id')).scalars().all() == [1.5, 0.83, None]
    finally:
        engine.dispose()
