from importlib import import_module

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    inspect,
    select,
)


def test_partial_sections_migration_preserves_existing_data(monkeypatch) -> None:
    revision = import_module('migrations.versions.7be42c6a109d_allow_partial_cv_sections')
    engine = create_engine('sqlite:///:memory:')
    metadata = MetaData()
    tables = {
        name: Table(
            name, metadata, Column('id', Integer, primary_key=True),
            *(Column(field, String(255), nullable=False) for field in fields),
        )
        for name, fields in {
            'educations': ['institution'],
            'work_experiences': ['company_name', 'position'],
            'projects': ['name'],
            'certificates': ['name'],
        }.items()
    }
    try:
        with engine.begin() as connection:
            metadata.create_all(connection)
            for table in tables.values():
                connection.execute(table.insert().values(
                    id=1, **{column.name: 'Existing value' for column in table.c if column.name != 'id'},
                ))
            monkeypatch.setattr(revision, 'op', Operations(MigrationContext.configure(connection)))
            revision.upgrade()
            for name, table in tables.items():
                columns = inspect(connection).get_columns(name)
                assert all(column['nullable'] for column in columns if column['name'] != 'id')
                row = connection.execute(select(table)).one()
                assert row[1] == 'Existing value'
                connection.execute(table.insert().values(
                    id=2, **{column.name: None for column in table.c if column.name != 'id'},
                ))
    finally:
        engine.dispose()
