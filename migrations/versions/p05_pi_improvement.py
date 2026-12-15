"""Persist improvement plans without changing recruitment tables."""
# ruff: noqa: INP001

from alembic import op

revision = 'p05_pi_improvement'
down_revision = 'p03_pi_investigation'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE pi.improvement (
            id uuid PRIMARY KEY,
            creator_id uuid NOT NULL,
            responsible_id uuid NOT NULL,
            session_ids uuid[] NOT NULL CHECK (cardinality(session_ids) BETWEEN 1 AND 12),
            jd_ids uuid[] NOT NULL,
            request jsonb NOT NULL,
            baseline jsonb NOT NULL,
            investigation jsonb,
            scenario_result jsonb,
            status text NOT NULL DEFAULT 'DRAFT'
                CHECK (status IN ('DRAFT','APPROVED','APPLIED','EVALUATED','CANCELLED')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            planned_at timestamptz NOT NULL,
            applied_at timestamptz,
            before_window jsonb,
            evaluation jsonb,
            transitions jsonb NOT NULL DEFAULT '[]',
            CHECK ((applied_at IS NULL) = (before_window IS NULL)),
            CHECK ((status IN ('APPLIED','EVALUATED')) = (applied_at IS NOT NULL)),
            CHECK (status <> 'EVALUATED' OR (evaluation IS NOT NULL AND evaluation->>'status' = 'observed'))
        )
    """)
    op.execute('CREATE INDEX pi_improvement_jds ON pi.improvement USING gin (jd_ids)')
    op.execute('CREATE INDEX pi_improvement_latest ON pi.improvement (created_at DESC)')
    op.execute("""
        CREATE FUNCTION pi.protect_improvement_snapshots() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(OLD.request, OLD.baseline, OLD.investigation, OLD.scenario_result,
                   OLD.session_ids, OLD.jd_ids, OLD.creator_id, OLD.responsible_id,
                   OLD.planned_at, OLD.created_at)
                IS DISTINCT FROM
               ROW(NEW.request, NEW.baseline, NEW.investigation, NEW.scenario_result,
                   NEW.session_ids, NEW.jd_ids, NEW.creator_id, NEW.responsible_id,
                   NEW.planned_at, NEW.created_at)
              OR (OLD.before_window IS NOT NULL AND ROW(OLD.before_window, OLD.applied_at)
                  IS DISTINCT FROM ROW(NEW.before_window, NEW.applied_at))
              OR (OLD.status = 'EVALUATED' AND OLD.evaluation IS DISTINCT FROM NEW.evaluation)
            THEN
                RAISE EXCEPTION 'Improvement evidence is immutable';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("""
        CREATE TRIGGER pi_improvement_immutable BEFORE UPDATE ON pi.improvement
            FOR EACH ROW EXECUTE FUNCTION pi.protect_improvement_snapshots()
    """)


def downgrade() -> None:
    op.execute('DROP TABLE pi.improvement')
    op.execute('DROP FUNCTION pi.protect_improvement_snapshots()')
