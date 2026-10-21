"""Replace template roles with ATS roles and enforce case-insensitive identities."""

from alembic import op
import sqlalchemy as sa

revision = 'e14b7d92a610'
down_revision = 'd93a6c2e701f'
branch_labels = None
depends_on = None

ROLES = ('ADMIN', 'HR_MANAGER', 'HR', 'HIRING_MANAGER', 'TECHNICAL_INTERVIEWER')


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '15s'"))
        op.execute(sa.text('LOCK TABLE users IN ACCESS EXCLUSIVE MODE'))
    for field in ('email', 'username'):
        duplicates = connection.execute(
            sa.text(
                f'SELECT lower({field}) FROM users GROUP BY lower({field}) HAVING count(*) > 1 LIMIT 1'
            )
        ).first()
        if duplicates:
            raise RuntimeError(
                'Resolve case-insensitive duplicate user identities before upgrading.'
            )
    # Legacy USER has no unambiguous ATS role. Require explicit assignment instead
    # of silently promoting old accounts to a business role.
    if connection.execute(
        sa.text("SELECT id FROM users WHERE role = 'USER' LIMIT 1")
    ).first():
        raise RuntimeError(
            'Legacy USER accounts require an explicit ATS role migration before upgrading.'
        )
    if connection.dialect.name == 'postgresql':
        sa.Enum(*ROLES, name='ats_role').create(connection)
        op.execute(
            sa.text(
                'ALTER TABLE users ALTER COLUMN role TYPE ats_role USING role::text::ats_role'
            )
        )
        op.execute(sa.text('DROP TYPE role'))
        op.execute(sa.text('ALTER TYPE ats_role RENAME TO role'))
    else:
        with op.batch_alter_table('users') as batch:
            batch.alter_column(
                'role',
                existing_type=sa.String(5),
                type_=sa.Enum(*ROLES, name='role'),
                existing_nullable=False,
            )
    op.create_index(
        'uq_users_email_lower', 'users', [sa.text('lower(email)')], unique=True
    )
    op.create_index(
        'uq_users_username_lower', 'users', [sa.text('lower(username)')], unique=True
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.execute(
        sa.text("SELECT id FROM users WHERE role <> 'ADMIN' LIMIT 1")
    ).first():
        raise RuntimeError(
            'ATS accounts must be reassigned before restoring template roles.'
        )
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_index('uq_users_username_lower', table_name='users')
    if connection.dialect.name == 'postgresql':
        sa.Enum('USER', 'ADMIN', name='template_role').create(connection)
        op.execute(
            sa.text(
                'ALTER TABLE users ALTER COLUMN role TYPE template_role USING role::text::template_role'
            )
        )
        op.execute(sa.text('DROP TYPE role'))
        op.execute(sa.text('ALTER TYPE template_role RENAME TO role'))
    else:
        with op.batch_alter_table('users') as batch:
            batch.alter_column(
                'role',
                existing_type=sa.Enum(*ROLES, name='role'),
                type_=sa.Enum('USER', 'ADMIN', name='role'),
                existing_nullable=False,
            )
