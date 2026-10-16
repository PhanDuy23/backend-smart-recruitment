"""Store experience in whole months instead of decimal years."""

from alembic import op
import sqlalchemy as sa

revision = 'c42e9b17a803'
down_revision = '8f249f6bd6da'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table, old, new in (
        ('cvs', 'total_years_of_experience', 'total_months_of_experience'),
        ('cv_skills', 'years_of_experience', 'months_of_experience'),
    ):
        op.execute(sa.text(f'UPDATE {table} SET {old} = ROUND({old} * 12)'))
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                old, new_column_name=new, existing_type=sa.Numeric(5, 2),
                type_=sa.Integer(), existing_nullable=True,
                postgresql_using=f'{old}::integer',
            )


def downgrade() -> None:
    for table, old, new in (
        ('cvs', 'total_months_of_experience', 'total_years_of_experience'),
        ('cv_skills', 'months_of_experience', 'years_of_experience'),
    ):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                old, new_column_name=new, existing_type=sa.Integer(),
                type_=sa.Numeric(5, 2), existing_nullable=True,
                postgresql_using=f'{old}::numeric / 12',
            )
        if op.get_bind().dialect.name != 'postgresql':
            op.execute(sa.text(f'UPDATE {table} SET {new} = ROUND({new} / 12.0, 2)'))
