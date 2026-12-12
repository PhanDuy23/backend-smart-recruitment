"""Investigation results and exclusive execution slot."""
# ruff: noqa: INP001

from alembic import op

revision = 'p03_pi_investigation'
down_revision = 'p01_process_event_foundation'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE pi.investigation (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            request jsonb NOT NULL,
            status text NOT NULL CHECK (status IN
                ('running','completed','partial','insufficient_data','failed','cancelled')),
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL DEFAULT (now() + interval '90 seconds'),
            result jsonb NOT NULL DEFAULT '{}'::jsonb
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX pi_investigation_active
        ON pi.investigation ((1)) WHERE status = 'running'
    """)
    op.execute(
        'CREATE INDEX pi_investigation_owner ON pi.investigation (owner_id, created_at DESC)'
    )


def downgrade() -> None:
    op.execute('DROP TABLE pi.investigation')
