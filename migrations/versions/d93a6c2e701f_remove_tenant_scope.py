"""Remove tenant scope from recruitment data.

Tenant identifiers cannot be reconstructed by a downgrade. Restore a database
backup if the original ownership data is needed again.
"""

from alembic import op
import sqlalchemy as sa

revision = 'd93a6c2e701f'
down_revision = 'c42e9b17a803'
branch_labels = None
depends_on = None

TABLES = (
    'candidates', 'certificates', 'cv_languages', 'cv_embeddings', 'projects',
    'cv_files', 'cv_skills', 'cvs', 'educations', 'languages', 'skills',
    'work_experiences',
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        # Prevent uploads from changing lookup data between the check and DDL.
        op.execute(sa.text('SET LOCAL lock_timeout = \'15s\''))
        op.execute(sa.text(
            'LOCK TABLE ' + ', '.join(TABLES) + ' IN ACCESS EXCLUSIVE MODE'
        ))
    for table in ('skills', 'languages'):
        duplicate = bind.execute(sa.text(
            f'SELECT name FROM {table} GROUP BY name HAVING COUNT(*) > 1 LIMIT 1'
        )).first()
        if duplicate:
            raise RuntimeError(
                f'{table} has duplicate names. Resolve them before removing scope.'
            )

    for table in ('skills', 'languages'):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f'uq_{table}_tenant_id_name', type_='unique')
            batch.create_unique_constraint(f'uq_{table}_name', ['name'])

    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            index = (
                'ix_cv_embeddings_tenant_id_type'
                if table == 'cv_embeddings' else f'ix_{table}_tenant_id'
            )
            batch.drop_index(index)
            batch.drop_column('tenant_id')

    op.create_index(
        'ix_cv_embeddings_embedding_type', 'cv_embeddings', ['embedding_type']
    )


def downgrade() -> None:
    raise RuntimeError(
        'Original tenant identifiers were removed and cannot be reconstructed. '
        'Restore a pre-migration database backup to recover them.'
    )
